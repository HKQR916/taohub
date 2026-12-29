"""Guide pagination, cache boundaries, and authenticated EPG visibility."""
import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import test_access as base
from test_access import app, CHANNEL
from epg import GuideCache, guide_range, guide_search_query, filter_search_events, escape_tvh_regex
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

    def test_search_validation_acl_and_zero_grants_skip_upstream(self):
        self.assertEqual(self.request('/api/guide/search?q=News')[0],401)
        self.assertEqual(self.request('/api/guide/search?q=',user='viewer')[0],400)
        self.assertEqual(self.request('/api/guide/search?q='+('a'*201),user='viewer')[0],400)
        with patch.object(app,'tvh_json') as upstream:
            self.assertEqual(self.request('/api/guide/search?q=News&channel='+OTHER,user='viewer')[0],403)
            self.access.config['accounts'][1]['channel_access']['tags']=[]
            code,body,_=self.request('/api/guide/search?q=News',user='viewer')
            self.assertEqual(code,200);self.assertEqual(json.loads(body)['events'],[])
            upstream.assert_not_called()

    def test_search_multi_day_escaping_shared_cache_isolation_and_truncated(self):
        future=self.start+3*86400
        rows=[
            dict(channelUuid=CHANNEL,title='NHK News (HD)',summary='Evening bulletin',eventId=10,start=future,stop=future+1800),
            dict(channelUuid=OTHER,title='NHK News (HD)',summary='Hidden channel',eventId=11,start=future+60,stop=future+1860),
        ]
        calls=[]
        def fetch(path,params,**kwargs):
            calls.append(params)
            return dict(entries=rows,totalCount=600)
        with patch.object(app,'tvh_json',side_effect=fetch):
            admin_code,admin_body,_=self.request('/api/guide/search?q=NHK+News+(HD)',user='admin')
            viewer_code,viewer_body,_=self.request('/api/guide/search?q=NHK+News+(HD)',user='viewer')
        self.assertEqual(admin_code,200);self.assertEqual(viewer_code,200)
        admin_data=json.loads(admin_body);viewer_data=json.loads(viewer_body)
        self.assertEqual(len(admin_data['events']),2)
        self.assertEqual(len(viewer_data['events']),1)
        self.assertEqual(viewer_data['events'][0]['channelUuid'],CHANNEL)
        self.assertTrue(viewer_data['truncated'])
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0]['title'],escape_tvh_regex('NHK News (HD)'))
        self.assertEqual(calls[0]['fulltext'],1)
        self.assertNotIn(b'Hidden channel',viewer_body)

    def test_search_multi_token_channel_and_title_fallback(self):
        future=self.start+4*86400
        calls=[]
        def fetch(path,params,**kwargs):
            calls.append(params.get('title',''))
            if params.get('title')=='Allowed News':
                return dict(entries=[],totalCount=0)
            return dict(entries=[
                dict(channelUuid=CHANNEL,title='Evening News',eventId=21,start=future,stop=future+1800),
                dict(channelUuid=OTHER,title='Evening News',eventId=22,start=future,stop=future+1800),
            ],totalCount=2)
        with patch.object(app,'tvh_json',side_effect=fetch):
            code,body,_=self.request('/api/guide/search?q=Allowed+News',user='viewer')
        self.assertEqual(code,200)
        data=json.loads(body)
        self.assertEqual([e['eventId'] for e in data['events']],[21])
        self.assertEqual(calls,['Allowed News','News'])

    def test_search_rechecks_connection_and_principal_revision(self):
        future=self.start+2*86400
        event_row=dict(channelUuid=CHANNEL,title='Special',eventId=30,start=future,stop=future+1800)
        def revoke(path,params,**kwargs):
            self.access.config['accounts'][1]['channel_access']=dict(mode='selected',scope=app.visibility_scope(),tags=[],channels=[],excluded=[])
            self.access.config['revision']+=1
            return dict(entries=[event_row],totalCount=1)
        with patch.object(app,'tvh_json',side_effect=revoke):
            code,body,_=self.request('/api/guide/search?q=Special',user='viewer')
        self.assertEqual(code,200);self.assertEqual(json.loads(body)['events'],[])
        app.GUIDE_CACHE.clear()
        self.access.config['accounts'][1]['channel_access']['tags']=['hk']
        orig_rev=app.CONFIG_REVISION
        def bump(path,params,**kwargs):
            app.CONFIG_REVISION+=1
            return dict(entries=[event_row],totalCount=1)
        try:
            with patch.object(app,'tvh_json',side_effect=bump):
                self.assertEqual(self.request('/api/guide/search?q=Special',user='viewer')[0],409)
        finally:
            app.CONFIG_REVISION=orig_rev

    def test_search_filter_helper_matches_tokens_across_fields(self):
        ch_map={CHANNEL:dict(id=CHANNEL,name='NHK General',number=101)}
        ev=[
            dict(channelUuid=CHANNEL,title='World News',summary='Daily update',start=100,stop=200),
            dict(channelUuid=CHANNEL,title='Cooking Show',summary='Soup',start=300,stop=400),
            dict(channelUuid=OTHER,title='World News',summary='Other',start=100,stop=200),
        ]
        res=filter_search_events(ev,ch_map,'101 news')
        self.assertEqual([r['title'] for r in res],['World News'])

    def test_search_time_bounds_and_filter_only_query(self):
        now=int(self.start)
        t1=now+3600
        t2=now+5*3600
        t3=now+30*3600
        seen_params=[]
        def fetch(path,params,**kwargs):
            seen_params.append(params)
            return dict(entries=[
                dict(channelUuid=CHANNEL,title='Morning Show',eventId=41,start=t1,stop=t1+1800),
                dict(channelUuid=CHANNEL,title='Noon News',eventId=42,start=t2,stop=t2+1800),
                dict(channelUuid=CHANNEL,title='Tomorrow Drama',eventId=43,start=t3,stop=t3+1800),
            ],totalCount=3)
        with patch.object(app,'tvh_json',side_effect=fetch):
            code,body,_=self.request(f'/api/guide/search?from={now}&to={now+6*3600}',user='viewer')
        self.assertEqual(code,200)
        data=json.loads(body)
        self.assertEqual([e['eventId'] for e in data['events']],[41,42])
        self.assertNotIn('title',seen_params[0])
        self.assertEqual(self.request(f'/api/guide/search?from={now+3600}&to={now}',user='viewer')[0],400)
        self.assertEqual(self.request('/api/guide/search?from=notanumber',user='viewer')[0],400)
        self.assertEqual(self.request(f'/api/guide/search?from={now}&to={now+20*86400}',user='viewer')[0],400)
        self.assertEqual(self.request('/api/guide/search',user='viewer')[0],400)

    def test_search_scripts_require_auth(self):
        for p in ('/search.js','/search-ui.js'):
            self.assertEqual(self.request(p,user=None)[0],401)
            self.assertEqual(self.request(p,user='viewer')[0],200)

    def test_dvr_state_serialization_and_cache_invalidation(self):
        rec_uuid='d'*32
        ev_rec=app.event(dict(eventId=1,channelUuid=CHANNEL,title='Live Rec',start=100,stop=200,dvrState='recording',dvrUuid=rec_uuid))
        self.assertEqual(ev_rec['dvrState'],'recording')
        self.assertEqual(ev_rec['dvrUuid'],rec_uuid)
        ev_sched=app.event(dict(eventId=2,channelUuid=CHANNEL,title='Sched',start=200,stop=300,dvrState='scheduled'))
        self.assertEqual(ev_sched['dvrState'],'scheduled')
        self.assertNotIn('dvrUuid',ev_sched)
        self.assertEqual(app.event(dict(eventId=3,channelUuid=CHANNEL,title='Err',start=300,stop=400,dvrState='recordingError'))['dvrState'],'failed')
        self.assertEqual(app.event(dict(eventId=4,channelUuid=CHANNEL,title='Done',start=400,stop=500,dvrState='completed'))['dvrState'],'completed')
        ev_clean=app.event(dict(eventId=5,channelUuid=CHANNEL,title='Plain',start=500,stop=600,dvrState='unknown',dvrUuid='not-a-uuid'))
        self.assertNotIn('dvrState',ev_clean)
        self.assertNotIn('dvrUuid',ev_clean)
        now=int(self.start)
        def fetch(path,params,**kwargs):
            return dict(entries=[
                dict(channelUuid=CHANNEL,title='Rec Show',eventId=51,start=now+60,stop=now+1800,dvrState='recording',dvrUuid=rec_uuid),
                dict(channelUuid=CHANNEL,title='Sched Show',eventId=52,start=now+1800,stop=now+3600,dvrState='scheduled'),
            ],totalCount=2)
        with patch.object(app,'tvh_json',side_effect=fetch):
            code,body,_=self.request(f'/api/guide?from={now}&to={now+10800}',user='viewer')
            self.assertEqual(code,200)
            events=json.loads(body)['events']
            self.assertEqual([e.get('dvrState') for e in events],['recording','scheduled'])
            self.assertEqual(events[0].get('dvrUuid'),rec_uuid)
            code,body,_=self.request('/api/guide/search?q=Show',user='viewer')
            self.assertEqual(code,200)
            self.assertEqual([e.get('dvrState') for e in json.loads(body)['events']],['recording','scheduled'])
        import sys
        with patch.dict(sys.modules,{app.__name__:app}), \
             patch.object(app.recordings,'management',return_value={'saved':True}) as mgmt, \
             patch.object(app.GUIDE_CACHE,'clear') as clear_cache:
            code,body,_=self.request('/api/recordings/manage',{'kind':'entry','action':'save'},user='admin')
            self.assertEqual(code,200)
            mgmt.assert_called_once()
            clear_cache.assert_called_once()

    def test_zh_cross_script_folding_regex_cache_and_auth(self):
        import re as regex_mod
        import zh_search
        self.assertEqual(zh_search.build_tvh_regex('NHK News (HD)'), escape_tvh_regex('NHK News (HD)'))
        pat_simp = zh_search.build_tvh_regex('圣诞')
        pat_trad = zh_search.build_tvh_regex('聖誕')
        self.assertEqual(pat_simp, pat_trad)
        self.assertEqual(pat_simp, '(圣|聖)(誕|诞)')
        for a, b, c in [('凤凰卫视', '鳳凰衛視', '鳳凰衞視'), ('台湾', '台灣', '臺灣')]:
            self.assertEqual(zh_search.fold_zh(a), zh_search.fold_zh(b))
            self.assertEqual(zh_search.fold_zh(b), zh_search.fold_zh(c))
            rx = regex_mod.compile(zh_search.build_tvh_regex(a))
            self.assertIsNotNone(rx.search(b))
            self.assertIsNotNone(rx.search(c))
        long_q = '聖誕特別音樂會' * 10
        long_rx = zh_search.build_tvh_regex(long_q)
        self.assertLessEqual(len(long_rx), 512)
        self.assertIn(long_q, long_rx)
        self.assertIn(zh_search.fold_zh(long_q), long_rx)

        # Shared cache entry across Simplified / Traditional
        future = self.start + 2 * 86400
        seen = []
        rows = [
            dict(channelUuid=CHANNEL, title='聖誕特別音樂會', summary='現場直播', eventId=71, start=future, stop=future + 3600),
            dict(channelUuid=CHANNEL, title='午間新聞', summary='香港及國際新聞', eventId=72, start=future + 3600, stop=future + 5400),
            dict(channelUuid=CHANNEL, title='中央电视台新闻联播', summary='晚间新闻', eventId=73, start=future + 5400, stop=future + 7200),
        ]
        def fetch(path, params, **kwargs):
            seen.append(params.get('title', ''))
            pat = params.get('title', '')
            if not pat:
                return dict(entries=rows, totalCount=len(rows))
            rx = regex_mod.compile(pat, regex_mod.IGNORECASE)
            matched = [r for r in rows if rx.search(r['title']) or rx.search(r.get('summary', ''))]
            return dict(entries=matched, totalCount=len(matched))
        orig_channels = self.access.config['accounts'][1]['channel_access']
        self.assertEqual(self.request('/zh-variants.js', user=None)[0], 401)
        self.assertEqual(self.request('/zh-variants.js', user='viewer')[0], 200)
        self.assertEqual(self.request('/channel-picker.js', user=None)[0], 401)
        self.assertEqual(self.request('/channel-picker.js', user='viewer')[0], 200)
        from urllib.parse import quote
        with patch.object(app, 'tvh_json', side_effect=fetch):
            c1, b1, _ = self.request('/api/guide/search?q=' + quote('圣诞'), user='viewer')
            c2, b2, _ = self.request('/api/guide/search?q=' + quote('聖誕'), user='viewer')
            c3, b3, _ = self.request('/api/guide/search?q=' + quote('圣诞 音乐'), user='viewer')
            c4, b4, _ = self.request('/api/guide/search?q=' + quote('電視'), user='viewer')
            c5, b5, _ = self.request('/api/guide/search?q=' + quote('新闻'), user='viewer')
        self.assertEqual((c1, c2, c3, c4, c5), (200, 200, 200, 200, 200))
        self.assertEqual([e['eventId'] for e in json.loads(b1)['events']], [71])
        self.assertEqual([e['eventId'] for e in json.loads(b2)['events']], [71])
        self.assertEqual([e['eventId'] for e in json.loads(b3)['events']], [71])
        self.assertEqual([e['eventId'] for e in json.loads(b4)['events']], [73])
        self.assertEqual([e['eventId'] for e in json.loads(b5)['events']], [72, 73])
        # First two queries ('圣诞' & '聖誕') share the exact same cache entry
        self.assertEqual(seen[0], '(圣|聖)(誕|诞)')
        self.assertEqual(seen.count('(圣|聖)(誕|诞)'), 1)
        self.assertEqual(orig_channels, self.access.config['accounts'][1]['channel_access'])

        # Simplified channel-name query matches Traditional channel name via fallback
        trad_ch = dict(id=CHANNEL, uuid=CHANNEL, name='鳳凰衛視中文台', number=22, enabled=True, tags=['hk'])
        with patch.object(app.Handler, 'permitted_channels', return_value=[trad_ch]), \
             patch.object(app, 'tvh_json', side_effect=lambda p, params, **kw: dict(entries=rows if not params.get('title') else [], totalCount=len(rows) if not params.get('title') else 0)):
            app.GUIDE_CACHE.clear()
            cf, bf, _ = self.request('/api/guide/search?q=' + quote('凤凰'), user='viewer')
        self.assertEqual(cf, 200)
        self.assertEqual(len(json.loads(bf)['events']), 3)

if __name__=='__main__':unittest.main()
