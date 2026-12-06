"""Isolated synthetic multi-Tvheadend dispatcher and revocation tests; no upstream."""
import importlib.util,json,tempfile,threading,sys,unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import Mock,patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import test_access as fixtures
from tvh_profiles import install,source_of

class ProfileHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.name='_profile_test_'+str(id(self));spec=importlib.util.spec_from_file_location(self.name,Path(__file__).resolve().parents[1]/'server.py');self.app=importlib.util.module_from_spec(spec);self.app._PROFILE_DATA_DIR=self.temp.name;sys.modules[self.name]=self.app;spec.loader.exec_module(self.app)
        self.app.CONFIG.update(url='http://primary.example',username='fixture',password='fixture-upstream')
        self.app.ACCESS.config.update(enabled=True,revision=1,accounts=[fixtures.account('admin','admin'),fixtures.account('alpha'),fixtures.account('beta')],trusted_cidrs=[],proxy_cidrs=[])
        self.app.channels=Mock(return_value=[{'id':fixtures.CHANNEL,'name':'Primary','number':1,'tags':[]}]);self.app.channel_tags=Mock(return_value=[])
        handler=install(self.app);self.registry=self.app.TVH_PROFILES;self.server=ThreadingHTTPServer(('127.0.0.1',0),handler);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)
        self.app.cleanup();self.app.TRANSLATOR.close();self.registry.cleanup()
        for key,module in list(self.registry.modules.items()):
            if key!='default':sys.modules.pop(module.__name__,None)
        sys.modules.pop(self.name,None);self.temp.cleanup()
    def request(self,path,body=None,user='admin',headers=None,method=None):
        h={'Content-Type':'application/json',**(headers or {})}
        if user:h['Authorization']=fixtures.authorization(user)
        request=Request(f'http://127.0.0.1:{self.server.server_port}'+path,None if body is None else json.dumps(body).encode(),h,method=method)
        try:
            with urlopen(request,timeout=5) as response:return response.status,response.read()
        except HTTPError as error:
            result=error.code,error.read();error.close();return result
    def add(self):
        code,raw=self.request('/api/tvh-servers',{'revision':self.registry.read()['revision'],'action':'add','name':'Secondary','url':'http://secondary.example','username':'synthetic','password':'fixture-secondary-secret'})
        self.assertEqual(code,200,raw);return next(r['id'] for r in json.loads(raw)['all_servers'] if r['id']!='default')
    def grant(self,grants):
        code,body=self.request('/api/tvh-servers',{'revision':self.registry.read()['revision'],'action':'permissions','grants':grants,'guest_servers':[]});self.assertEqual(code,200,body)
    def test_https_entry_is_host_global_and_public_before_profile_acl(self):
        import os
        with patch.dict(os.environ,{'TAOHUB_TAILSCALE_HTTPS_URL':'https://tv.tail123.ts.net'}):
            for path in ['/api/https-entry','/tvh/'+('f'*32)+'/api/https-entry']:
                code,body=self.request(path,user=None);self.assertEqual(code,200);self.assertEqual(json.loads(body),{'url':'https://tv.tail123.ts.net'})
        self.assertEqual(self.request('/api/channels',user=None)[0],401)
        self.assertEqual(self.request('/https-entry.js',user=None)[0],200)

    def test_original_server_is_read_only_legacy_default_on_first_read(self):
        code,raw=self.request('/api/tvh-servers',user='alpha');self.assertEqual(code,200)
        self.assertEqual([r['id'] for r in json.loads(raw)['servers']],['default']);self.assertFalse(self.registry.path.exists());self.assertNotIn('fixture-upstream',raw.decode())
    def test_only_admin_can_manage_and_nonadmin_gets_no_connection_details(self):
        self.assertEqual(self.request('/api/tvh-servers',{},user='alpha')[0],403)
        second=self.add();code,raw=self.request('/api/tvh-servers',user='alpha');self.assertEqual(code,200);self.assertNotIn('secondary.example',raw.decode());self.assertNotIn('fixture-secondary-secret',raw.decode());self.assertNotIn(second,raw.decode())
    def test_forbidden_source_rejected_before_runtime_or_upstream(self):
        second=self.add()
        for path in [f'/tvh/{second}/api/channels',f'/tvh/{second}/api/recordings',f'/tvh/{second}/api/now',f'/tvh/{second}/api/play']:
            self.assertEqual(self.request(path,{} if path.endswith('/play') else None,user='alpha')[0],403)
        self.assertNotIn(second,self.registry.modules);self.app.channels.assert_not_called()
    def test_source_caches_and_simultaneous_channels_with_identical_ids_do_not_mix(self):
        second=self.add();self.grant({'alpha':['default'],'beta':[second]});child=self.registry.runtime(second);child.channels=Mock(return_value=[{'id':fixtures.CHANNEL,'name':'Secondary','number':9,'tags':[]}]);child.channel_tags=Mock(return_value=[])
        code,raw=self.request('/api/channels',user='alpha');self.assertEqual(code,200);self.assertEqual(json.loads(raw)['channels'][0]['name'],'Primary')
        code,raw=self.request('/tvh/'+second+'/api/channels',user='beta');self.assertEqual(code,200);self.assertEqual(json.loads(raw)['channels'][0]['name'],'Secondary')
        self.assertIsNot(child.CACHE,self.app.CACHE);self.assertIsNot(child.TRACK_CACHE,self.app.TRACK_CACHE);self.assertIs(child.SESSIONS,self.app.SESSIONS);self.assertIs(child.ACCESS,self.app.ACCESS);self.assertNotEqual(child.visibility_scope(),self.app.visibility_scope())
        self.assertEqual(self.request('/api/channels',user='beta')[0],403)
    def test_header_and_prefix_conflict_head_and_malformed_source(self):
        second=self.add();child=self.registry.runtime(second);child.channels=Mock(return_value=[{'id':fixtures.CHANNEL,'name':'Secondary','tags':[]}]);child.channel_tags=Mock(return_value=[])
        self.assertEqual(self.request('/tvh/'+second+'/api/channels',headers={'X-Harbour-Server':'default'})[0],403)
        self.assertEqual(self.request('/tvh/../../api/channels')[0],400)
        self.assertEqual(self.request('/tvh/'+second+'/api/channels',method='HEAD')[0],200)
    def test_revoke_server_access_stops_session_and_old_token_does_not_bypass(self):
        second=self.add();self.grant({'alpha':[second]});folder=Path(self.temp.name)/'media';folder.mkdir();(folder/'seg00000001.m4s').write_bytes(b'synthetic-media')
        item=SimpleNamespace(id='b'*32,source_profile=second,owner='account:alpha',media_token='f'*48,folder=folder,last_seen=0,stop=Mock(),channel=fixtures.CHANNEL)
        self.app.SESSIONS[item.id]=item
        path='/tvh/'+second+'/hls/'+item.id+'/'+'f'*48+'/seg00000001.m4s'
        self.assertEqual(self.request(path,user=None),(200,b'synthetic-media'))
        self.grant({'alpha':[]});self.assertNotIn(item.id,self.app.SESSIONS);item.stop.assert_called_once();self.assertNotEqual(self.request(path,user=None)[0],200)
    def test_connection_edit_stops_only_that_source_and_rename_does_not_stop(self):
        second=self.add();child=self.registry.runtime(second)
        first=SimpleNamespace(id='a'*32,owner='account:admin',source_profile='default',stop=Mock());other=SimpleNamespace(id='b'*32,owner='account:admin',source_profile=second,stop=Mock());self.app.SESSIONS.update({first.id:first,other.id:other})
        old=child.connection_snapshot();code,raw=self.request('/api/tvh-servers',{'revision':self.registry.read()['revision'],'action':'update','id':second,'name':'Renamed','url':old['url'],'username':old['username'],'password':''});self.assertEqual(code,200,raw);self.assertIn(other.id,self.app.SESSIONS)
        code,raw=self.request('/api/tvh-servers',{'revision':self.registry.read()['revision'],'action':'update','id':second,'name':'Renamed','url':'http://new.example','username':'synthetic','password':'new-fixture'});self.assertEqual(code,200,raw);self.assertIn(first.id,self.app.SESSIONS);self.assertNotIn(other.id,self.app.SESSIONS);first.stop.assert_not_called()
    def test_rename_only_updates_shared_label_without_credentials_or_disruption(self):
        second=self.add();child=self.registry.runtime(second)
        configs={key:module.connection_snapshot() for key,module in self.registry.modules.items()}
        item=SimpleNamespace(id='e'*32,source_profile=second,owner='account:admin',stop=Mock());self.app.SESSIONS[item.id]=item
        for profile in ('default',second):
            revision=self.registry.read()['revision']
            code,raw=self.request('/api/tvh-servers',{'revision':revision,'action':'rename','id':profile,'name':'  家中 TVH · 日本  ','url':'http://ignored.example','password':'ignored-fixture'})
            self.assertEqual(code,200,raw);self.assertEqual(next(r['name'] for r in json.loads(raw)['servers'] if r['id']==profile),'家中 TVH · 日本')
            self.assertEqual(self.request('/api/tvh-servers',{'revision':revision,'action':'rename','id':profile,'name':'Stale'})[0],409)
        self.assertEqual(configs,{key:module.connection_snapshot() for key,module in self.registry.modules.items()});self.assertIn(item.id,self.app.SESSIONS);item.stop.assert_not_called()
        self.grant({'alpha':[second]})
        code,raw=self.request('/api/tvh-servers',user='alpha');self.assertEqual(code,200);self.assertEqual(json.loads(raw)['servers'][0]['name'],'家中 TVH · 日本')
        self.assertEqual(self.request('/api/tvh-servers',{'revision':self.registry.read()['revision'],'action':'rename','id':second,'name':'Denied'},user='alpha')[0],403)
        for name in ('',' '*3,'x'*81,'Line\nBreak',123):
            self.assertEqual(self.request('/api/tvh-servers',{'revision':self.registry.read()['revision'],'action':'rename','id':second,'name':name})[0],400)

    def test_global_account_routes_work_when_default_is_not_permitted(self):
        second=self.add();self.grant({'beta':[second]});self.assertEqual(self.request('/api/me',user='beta')[0],200);self.assertEqual(self.request('/api/tvh-servers',user='beta')[0],200)
    def test_revision_unknown_user_bad_origin_and_default_deletion(self):
        self.assertEqual(self.request('/api/tvh-servers',{'revision':99,'action':'permissions','grants':{},'guest_servers':[]})[0],409)
        self.assertEqual(self.request('/api/tvh-servers',{'revision':0,'action':'permissions','grants':{'missing':['default']},'guest_servers':[]})[0],400)
        self.assertEqual(self.request('/api/tvh-servers',{'revision':0,'action':'remove','id':'default'})[0],400)
        self.assertEqual(self.request('/api/tvh-servers',{'revision':0,'action':'permissions','grants':{},'guest_servers':[]},headers={'Origin':'https://evil.example'})[0],403)
    def test_global_and_account_stream_caps_are_shared_across_sources(self):
        second=self.add();child=self.registry.runtime(second)
        for module in (self.app,child):
            module.channels=Mock(return_value=[{'id':fixtures.CHANNEL,'name':'One','tags':[]}])
            module.track_info=Mock(return_value={'has_video':True,'has_audio':True,'audio_tracks':1,'subtitles':[],'scan_known':False,'source_frame_rate':'25'})
            module.intel_bob_capability=Mock(return_value={'available':False})
        self.app.ACCESS.config['accounts'][0]['limits']['max_sessions']=1
        item=SimpleNamespace(id='d'*32,source_profile='default',channel=fixtures.CHANNEL,stop=Mock())
        self.app.Playback=Mock(return_value=item);child.Playback=Mock()
        code,body=self.request('/api/play',{'channel':fixtures.CHANNEL,'mode':'cpu','frame_rate':'25'});self.assertEqual(code,200,body)
        self.assertEqual(self.request('/tvh/'+second+'/api/play',{'channel':fixtures.CHANNEL,'mode':'cpu','frame_rate':'25'})[0],429);child.Playback.assert_not_called()
    def test_media_urls_are_scoped_without_rewriting_broadcast_text(self):
        from tvh_profiles import rewrite_urls
        second=self.add();value={'artwork':'/channel-logo/abc','url':'/hls/abc/master.m3u8','description':'/hls/this-is-programme-text'}
        output=rewrite_urls(value,second);self.assertEqual(output['artwork'],'/tvh/'+second+'/channel-logo/abc');self.assertEqual(output['description'],value['description'])
    def test_source_logo_checks_scope_before_fetch(self):
        second=self.add();self.grant({'beta':[second]});child=self.registry.runtime(second);child.channels=Mock(return_value=[{'id':fixtures.CHANNEL,'name':'Secondary','tags':[]}])
        import logos
        path=logos.reference('https://images.example/logo.png',fixtures.CHANNEL,child.connection_snapshot(),child.ARTWORK_SECRET)
        with patch.object(logos,'read',return_value=(b'image','image/png')) as fetch:
            self.assertEqual(self.request('/tvh/'+second+path,user='beta'),(200,b'image'))
            fetch.assert_called_once()
            self.assertEqual(self.request(path,user='beta')[0],403);self.assertEqual(fetch.call_count,1)

    def test_remove_releases_runtime_and_never_exposes_deleted_source(self):
        second=self.add();child=self.registry.runtime(second);name=child.__name__
        self.assertEqual(self.request('/api/tvh-servers',{'revision':self.registry.read()['revision'],'action':'remove','id':second})[0],200)
        self.assertNotIn(second,self.registry.modules);self.assertNotIn(name,sys.modules);self.assertEqual(self.request('/tvh/'+second+'/api/channels')[0],403)
