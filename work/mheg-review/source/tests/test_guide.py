"""Guide pagination, cache boundaries, and authenticated EPG visibility."""
import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import test_access as base
from test_access import app, CHANNEL
from epg import GuideCache, guide_range
from access import default_channel_access

OTHER='b'*32

class GuideQueryTests(unittest.TestCase):
    def test_hong_kong_midnight_range_and_window_limits(self):
        now=1792512600
        day=int((now+28800)//86400)*86400-28800
        self.assertEqual(guide_range({'from':[str(day)],'to':[str(day+10800)]},now)[:2],(day,day+10800))
        for query in [{}, {'from':['bad'],'to':['1']}, {'from':[str(day)],'to':[str(day+86400)]}, {'from':[str(day+7*86400)],'to':[str(day+7*86400+1)]}, {'from':[str(day)],'to':[str(day)]}]:
            with self.assertRaises(ValueError):guide_range(query,now)
        self.assertEqual(guide_range({'channel':[CHANNEL],'from':[str(day)],'to':[str(day+86400)]},now)[2],CHANNEL)

    def test_pagination_overlap_filters_and_cross_channel_contamination(self):
        calls=[];source=[dict(channelUuid=CHANNEL,eventId=i,title=str(i),start=5+i*10,stop=25+i*10) for i in range(5)]
        source.append(dict(channelUuid=OTHER,eventId=9,title='wrong channel',start=5,stop=20))
        def fetch(path,params):
            calls.append(params);start=params['start'];return {'entries':source[start:start+2],'totalCount':len(source)}
        events=GuideCache(page_size=2).get('source',10,70,CHANNEL,fetch)
        self.assertEqual(len(calls),3);self.assertEqual(len(events),5)
        filters=json.loads(calls[0]['filter'])
        self.assertEqual([(f['field'],f['comparison'],f['value']) for f in filters],[('start','lt',70),('stop','gt',10)])
        self.assertEqual(events[0]['start'],5) # Programme starting before the window remains visible.
        self.assertNotIn('mode',calls[0]);self.assertEqual(calls[0]['channel'],CHANNEL)

    def test_cache_shares_inflight_request_and_separates_sources_and_channels(self):
        cache=GuideCache();calls=[];gate=threading.Event()
        def fetch(*args):calls.append(1);gate.wait(3);return {'entries':[],'totalCount':0}
        with ThreadPoolExecutor(2) as pool:
            first=pool.submit(cache.get,'one',10,20,'',fetch);second=pool.submit(cache.get,'one',10,20,'',fetch)
            time.sleep(.02);gate.set();self.assertEqual(first.result(),[]);self.assertEqual(second.result(),[])
        self.assertEqual(len(calls),1)
        cache.get('two',10,20,'',fetch);cache.get('two',10,20,CHANNEL,fetch)
        self.assertEqual(len(calls),3);cache.clear();cache.get('two',10,20,CHANNEL,fetch);self.assertEqual(len(calls),4)
        cache.get('two',10,20,CHANNEL,fetch,refresh=True);self.assertEqual(len(calls),5)

    def test_failures_and_truncation_are_not_cached_as_missing_epg(self):
        cache=GuideCache(pages=1,page_size=1)
        with self.assertRaises(ValueError):cache.get('source',10,20,'',lambda *args:dict(entries=[dict(channelUuid=CHANNEL,start=1,stop=30)],totalCount=2))
        self.assertEqual(cache.get('source',10,20,'',lambda *args:dict(entries=[],totalCount=0)),[])
        cache=GuideCache(pages=3,page_size=1)
        with self.assertRaisesRegex(ValueError,'advance'):cache.get('source',10,20,'',lambda *args:dict(entries=[dict(channelUuid=CHANNEL,start=1,stop=30)],totalCount=4))

class GuideHTTPTests(unittest.TestCase):
    setUpClass=classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(base.AccessTests.tearDownClass.__func__)
    request=base.AccessTests.request
    def setUp(self):
        base.AccessTests.setUp(self);app.GUIDE_CACHE.clear()
        self.items=[dict(id=CHANNEL,name='Allowed',number=81,tags=['hk']),dict(id=OTHER,name='Secret channel',number=101,tags=['jp'])]
        p=patch.object(app,'channels',return_value=self.items);p.start();self.patches.append(p)
        self.access.config['accounts'][1]['channel_access']=dict(mode='selected',scope=app.visibility_scope(),tags=['hk'],channels=[],excluded=[])
        self.start=int(time.time()//1800)*1800
        self.path='/api/guide?from='+str(self.start)+'&to='+str(self.start+10800)
        self.events=[dict(channelUuid=c['id'],title=c['name'],eventId=i,start=self.start-60,stop=self.start+600) for i,c in enumerate(self.items)]
    def tearDown(self):app.GUIDE_CACHE.clear();base.AccessTests.tearDown(self)

    def test_authentication_and_static_modules(self):
        self.assertEqual(self.request(self.path)[0],401)
        for path in ['/guide.js','/guide-ui.js']:
            self.assertEqual(self.request(path)[0],401);self.assertEqual(self.request(path,user='viewer')[0],200)

    def test_shared_cache_cannot_leak_another_accounts_guide(self):
        with patch.object(app,'tvh_json',return_value=dict(entries=self.events,totalCount=2)) as upstream:
            admin=json.loads(self.request(self.path,user='admin')[1]);viewer=json.loads(self.request(self.path,user='viewer')[1])
        self.assertEqual(len(admin['events']),2);self.assertEqual(len(viewer['events']),1)
        self.assertEqual(viewer['events'][0]['title'],'Allowed');self.assertEqual(upstream.call_count,1)
        self.assertNotIn(b'Secret channel',json.dumps(viewer).encode())

    def test_single_channel_acl_invalid_range_and_no_grants_skip_upstream(self):
        with patch.object(app,'tvh_json') as upstream:
            self.assertEqual(self.request(self.path+'&channel='+OTHER,user='viewer')[0],403)
            self.assertEqual(self.request('/api/guide?from=0&to=99999999999',user='viewer')[0],400)
            self.access.config['accounts'][1]['channel_access']['tags']=[]
            data=json.loads(self.request(self.path,user='viewer')[1]);self.assertEqual(data['events'],[])
            upstream.assert_not_called()

    def test_current_tag_membership_rechecked_after_read_and_on_cache_hits(self):
        def fetch(*args,**kwargs):self.items[0]['tags']=[];return dict(entries=self.events,totalCount=2)
        with patch.object(app,'tvh_json',side_effect=fetch):
            data=json.loads(self.request(self.path,user='viewer')[1]);self.assertEqual(data['events'],[])
        self.items[0]['tags']=['hk']
        self.assertEqual(len(json.loads(self.request(self.path,user='viewer')[1])['events']),1)
        self.items[0]['tags']=[]
        self.assertEqual(json.loads(self.request(self.path,user='viewer')[1])['events'],[])

    def test_account_rule_replaced_during_upstream_read_is_reauthenticated(self):
        def fetch(*args,**kwargs):
            self.access.config['accounts'][1]['channel_access']=dict(mode='selected',scope=app.visibility_scope(),tags=[],channels=[],excluded=[])
            self.access.config['revision']+=1
            return dict(entries=self.events,totalCount=2)
        with patch.object(app,'tvh_json',side_effect=fetch):
            code,body,_=self.request(self.path,user='viewer')
        self.assertEqual(code,200);self.assertEqual(json.loads(body)['events'],[])

    def test_empty_epg_and_upstream_failure_are_distinct(self):
        with patch.object(app,'tvh_json',return_value=dict(entries=[],totalCount=0)):
            code,body,_=self.request(self.path+'&channel='+CHANNEL,user='viewer');self.assertEqual(code,200);self.assertEqual(json.loads(body)['events'],[])
        app.GUIDE_CACHE.clear()
        with patch.object(app,'tvh_json',side_effect=TimeoutError):self.assertEqual(self.request(self.path,user='viewer')[0],502)

if __name__=='__main__':unittest.main()
