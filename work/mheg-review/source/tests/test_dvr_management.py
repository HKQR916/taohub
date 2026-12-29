"""DVR write boundaries and real TVH parameter encoding; no live service required."""
import io
import json
import time
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock
import recordings

class Denied(Exception):pass
class ManagementTests(unittest.TestCase):
    def setUp(self):
        self.cid='a'*32;self.profile='c'*32;self.uid='b'*32;self.scope='fixture-scope';self.calls=[];self.allowed={self.cid}
        self.rows={'config':[{'uuid':self.profile,'name':'Default','storage':'/private/recordings'}],
            'entry':[{'uuid':self.uid,'channel':self.cid,'title':{'eng':'Fixture'},'enabled':True,'start':int(time.time())+7200,'stop':int(time.time())+9000,'sched_status':'scheduled','config_name':self.profile,'filename':'/secret/file','url':'https://secret.invalid/key','owner':'private'}],
            'autorec':[],'timerec':[]}
        def allowed(channel):
            if channel not in self.allowed:raise Denied('Denied')
            return channel
        self.handler=SimpleNamespace(principal={'role':'admin','username':'fixture'},allowed_channel=Mock(side_effect=allowed),channel_rule=lambda:{},permitted_channels=lambda:[{'id':self.cid,'name':'Channel','number':1}])
        self.app=SimpleNamespace(ChannelAccessDenied=Denied,visibility_scope=lambda:self.scope,connection_snapshot=lambda:{'url':'https://tvh.example'},channel_access_restricted=lambda rule:False,upstream=Mock(side_effect=self.upstream))
    def upstream(self,path,params,**kwargs):
        self.calls.append((path,deepcopy(params),kwargs));result={}
        if path.endswith('/grid'):
            group=path.split('/')[3];rows=self.rows[group];start=params.get('start',0);result={'total':len(rows),'entries':rows[start:start+params.get('limit',500)]}
        elif path.endswith('/create'):
            group=path.split('/')[3];row=json.loads(params['conf']);row['uuid']='d'*30+str(['entry','autorec','timerec'].index(group))+str(len(self.rows[group]));self.rows[group].append(row);result={'uuid':row['uuid']}
        elif path=='/api/idnode/save':
            data=json.loads(params['node'])
            for rows in self.rows.values():
                for row in rows:
                    if row['uuid']==data['uuid']:row.update(data)
        elif path=='/api/idnode/delete' or path.endswith('/cancel') or path.endswith('/remove'):
            for key in self.rows:self.rows[key]=[r for r in self.rows[key] if r['uuid']!=params['uuid']]
        return io.BytesIO(json.dumps(result).encode())
    def request(self,kind='entry',action='save',row=None,**extra):
        return {'scope':self.scope,'kind':kind,'action':action,**({'uuid':row['uuid'],'revision':recordings.dvr_revision(kind,row)} if row else {}),**extra}
    def create(self,kind='entry',**extra):
        conf={'channel':self.cid,'config_name':self.profile,'title':{'eng':'Fixture'} if kind=='entry' else '^Fixture$', 'enabled':False}
        conf.update({'start':int(time.time())+7200,'stop':int(time.time())+9000} if kind=='entry' else {'start':60,'stop':120} if kind=='timerec' else {'start':-1,'start_window':120,'weekdays':[1,3]})
        return self.request(kind,settings={**conf,**extra})
    def test_guest_viewer_and_unsigned_admin_rejected_before_upstream(self):
        for principal in ({'role':'viewer','username':'fixture'},{'role':'admin','username':None},{'role':'viewer','username':None}):
            self.handler.principal=principal
            with self.assertRaises(Denied):recordings.management(self.app,self.handler)
        self.app.upstream.assert_not_called()
    def test_redacted_catalogue_profiles_and_channels(self):
        data=recordings.management(self.app,self.handler)
        for secret in ('filename','secret.invalid','storage','private','owner'):self.assertNotIn(secret,json.dumps(data))
        self.assertFalse(data['entry'][0]['failed']);self.rows['entry'][0].update(sched_status='completed',errorcode=1);self.assertTrue(recordings.management(self.app,self.handler)['entry'][0]['failed'])
        self.assertEqual(data['profiles'],[{'uuid':self.profile,'name':'Default'}]);self.assertEqual(data['scope'],self.scope)
    def test_invalid_operation_fields_and_scope_reject_before_upstream(self):
        cases=[self.request(kind='bad',settings={}),self.request(action='remove'),self.request(scope='other',settings={'enabled':False}),self.create(filename='/tmp/evil'),self.create(start=True),self.create(start=float('nan')),self.create(kind='autorec',weekdays=[8]),self.create(kind='timerec',start=1440),self.create(pri=99),self.create(title={'eng':''}),self.create(kind='timerec',start_extra=-1),self.create(title={'eng':9}),self.request(uuid='bad',revision='bad',settings={'enabled':False})]
        for body in cases:
            with self.subTest(body=body),self.assertRaises(ValueError):recordings.management(self.app,self.handler,body)
        self.app.upstream.assert_not_called()
    def test_new_channel_denial_happens_before_dvr_upstream(self):
        with self.assertRaises(Denied):recordings.management(self.app,self.handler,self.create(channel='f'*32))
        self.app.upstream.assert_not_called()
    def test_restricted_wildcard_rule_is_rejected(self):
        self.app.channel_access_restricted=lambda r:True
        with self.assertRaises(Denied):recordings.management(self.app,self.handler,self.create('autorec',channel=''))
        self.app.upstream.assert_not_called()
    def test_revoked_acl_blocks_old_revision_and_hides_row(self):
        row=deepcopy(self.rows['entry'][0]);self.allowed.clear()
        self.assertEqual(recordings.management(self.app,self.handler)['entry'],[])
        with self.assertRaises(Denied):recordings.management(self.app,self.handler,self.request(row=row,settings={'enabled':False}))
        self.assertTrue(all(kwargs['method']=='GET' for _,_,kwargs in self.calls))
    def test_conflict_does_not_write_and_volatile_fields_do_not_conflict(self):
        body=self.request(row=self.rows['entry'][0],settings={'enabled':False});self.rows['entry'][0]['comment']='external edit'
        with self.assertRaises(ValueError):recordings.management(self.app,self.handler,body)
        body=self.request(row=self.rows['entry'][0],settings={'enabled':False});self.rows['entry'][0]['filesize']=12345
        recordings.management(self.app,self.handler,body);self.assertFalse(self.rows['entry'][0]['enabled'])
    def test_create_types_and_tvheadend_time_string_encoding(self):
        for kind in ('entry','autorec','timerec'):
            result=recordings.management(self.app,self.handler,self.create(kind));self.assertIn('uuid',result)
            path,params,kwargs=self.calls[-1];self.assertEqual(path,'/api/dvr/'+kind+'/create');self.assertEqual(kwargs['method'],'POST');conf=json.loads(params['conf']);self.assertEqual(conf['config_name'],self.profile)
            if kind=='autorec':self.assertEqual((conf['start'],conf['start_window']),('Any','02:00'))
            if kind=='timerec':self.assertEqual((conf['start'],conf['stop']),('01:00','02:00'))
    def test_profile_invalid_range_and_expired_program_never_write(self):
        for body in (self.create(config_name='f'*32),self.create(stop=1),self.create(start=1,stop=2),self.create('autorec',minduration=60,maxduration=30)):
            with self.assertRaises(ValueError):recordings.management(self.app,self.handler,body)
        self.assertTrue(all(kwargs['method']=='GET' for _,_,kwargs in self.calls))
    def test_disable_enable_edit_delete_and_distinct_file_delete(self):
        for enabled in (False,True):recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],settings={'enabled':enabled}))
        recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],action='delete'));self.assertEqual(self.calls[-1][0],'/api/dvr/entry/cancel')
        self.rows['entry']=[{'uuid':self.uid,'channel':self.cid,'sched_status':'completed'}]
        recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],action='delete'));self.assertEqual(self.calls[-1][0],'/api/idnode/delete')
        self.rows['entry']=[{'uuid':self.uid,'channel':self.cid,'sched_status':'completed'}]
        recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],action='remove'));self.assertEqual(self.calls[-1][0],'/api/dvr/entry/remove')
    def test_active_file_delete_and_inactive_stop_rejected(self):
        with self.assertRaises(ValueError):recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],action='remove'))
        with self.assertRaises(ValueError):recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],action='stop'))
        self.rows['entry'][0]['sched_status']='recording'
        with self.assertRaises(ValueError):recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],action='delete'))
        with self.assertRaises(ValueError):recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],settings={'enabled':False}))
        recordings.management(self.app,self.handler,self.request(row=self.rows['entry'][0],action='stop'));self.assertEqual(self.calls[-1][0],'/api/dvr/entry/stop')
    def test_paging_is_bounded_and_does_not_drop_large_catalogues(self):
        self.rows['entry']=[{**self.rows['entry'][0],'uuid':f'{i:032x}'} for i in range(1001)];self.assertEqual(len(recordings.management(self.app,self.handler)['entry']),1001)
        offsets=[p['start'] for path,p,_ in self.calls if path=='/api/dvr/entry/grid'];self.assertEqual(offsets,[0,500,1000])
    def test_bad_upstream_json_and_oversized_response_are_sanitized(self):
        for response in (b'<html>private diagnostic</html>',b'x'*(4*1024*1024+1)):
            self.app.upstream=Mock(return_value=io.BytesIO(response))
            with self.assertRaises(ValueError) as caught:recordings.management(self.app,self.handler)
            self.assertNotIn('private',str(caught.exception))

    def test_entry_category_classifies_upcoming_finished_failed_and_removed(self):
        cases=[
            ({'uuid':'1'*32,'channel':self.cid,'sched_status':'scheduled'},'upcoming',False,False),
            ({'uuid':'2'*32,'channel':self.cid,'sched_status':'recording'},'upcoming',False,False),
            ({'uuid':'3'*32,'channel':self.cid,'sched_status':'nostate'},'upcoming',False,False),
            ({'uuid':'4'*32,'channel':self.cid,'sched_status':'completed','status':'Completed OK','errorcode':0},'finished',False,False),
            ({'uuid':'5'*32,'channel':self.cid,'sched_status':'completedError','status':'Time missed','errorcode':0},'failed',True,False),
            ({'uuid':'6'*32,'channel':self.cid,'sched_status':'completedError','status':'Too many data errors','errorcode':0},'failed',True,False),
            ({'uuid':'7'*32,'channel':self.cid,'sched_status':'completedWarning','status':'Completed OK with errors','errorcode':0},'failed',True,False),
            ({'uuid':'8'*32,'channel':self.cid,'sched_status':'completedError','status':'File missing','fileremoved':False,'errorcode':0},'removed',False,True),
            ({'uuid':'9'*32,'channel':self.cid,'sched_status':'completed','fileremoved':True,'errorcode':0},'removed',False,True),
        ]
        self.rows['entry']=[row for row,_,_,_ in cases]
        result=recordings.management(self.app,self.handler)['entry']
        by_id={r['uuid']:r for r in result}
        for row,cat,failed,removed in cases:
            got=by_id[row['uuid']]
            self.assertEqual((got['category'],got['failed'],got['removed']),(cat,failed,removed))

    def test_default_profile_ordered_first(self):
        self.rows['config']=[
            {'uuid':'1'*32,'name':'Anime'},
            {'uuid':'2'*32,'name':'News'},
            {'uuid':self.profile,'name':''},
            {'uuid':'3'*32,'name':'Radio'},
        ]
        profiles=recordings.management(self.app,self.handler)['profiles']
        self.assertEqual(profiles[0],{'uuid':self.profile,'name':'Default'})
        self.assertEqual([p['name'] for p in profiles],['Default','Anime','News','Radio'])
        # Fallback to named 'default' if no blank-name entry exists
        named=recordings.order_dvr_profiles([{'uuid':'1'*32,'name':'Anime'},{'uuid':'4'*32,'name':'Default Profile'}])
        self.assertEqual([p['uuid'] for p in named],['4'*32,'1'*32])

    def test_dvr_settings_defaults_validation_and_revisions(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            store=recordings.DvrSettings(Path(directory))
            snap=store.snapshot(can_edit=True)
            self.assertEqual(snap['settings'],{'instant_record_minutes':30})
            self.assertEqual(snap['revision'],0)
            for bad in ({},{'instant_record_minutes':0},{'instant_record_minutes':1441},{'instant_record_minutes':True},{'instant_record_minutes':'30'},{'instant_record_minutes':30,'extra':1}):
                with self.assertRaises(ValueError):store.save({'revision':0,'settings':bad})
            saved=store.save({'revision':0,'settings':{'instant_record_minutes':45}})
            self.assertEqual(saved['revision'],1)
            self.assertEqual(saved['settings']['instant_record_minutes'],45)
            self.assertIsNone(store.save({'revision':0,'settings':{'instant_record_minutes':60}}))
            self.assertEqual(store.snapshot()['settings']['instant_record_minutes'],45)
