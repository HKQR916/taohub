import json
import queue
from collections import deque
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import test_access as base
from test_access import app, CHANNEL
from datacast import DatacastSession, INPUT_BLOCK, INPUT_BLOCKS
import hls_captions


def cache():
    item=DatacastSession.__new__(DatacastSession)
    item.lock=threading.RLock();item.cache={};item.ring=deque()
    item.cache_bytes=item.ring_bytes=item.sequence=0
    item.error=None;item.created=time.monotonic()
    return item


class CarouselTests(unittest.TestCase):
    def test_recording_bursts_are_chunked_with_a_fixed_input_memory_bound(self):
        self.assertEqual(INPUT_BLOCK * INPUT_BLOCKS, 16 * 1024 * 1024)
        item=DatacastSession.__new__(DatacastSession)
        item.closed=False;item.error=None;item.input_bytes=0
        item.queue=queue.Queue(maxsize=2);item._fail=Mock()
        item.push(b'x'*(INPUT_BLOCK*2+1))
        self.assertEqual(item.queue.qsize(),2)
        self.assertEqual(item.input_bytes,INPUT_BLOCK*2)
        self.assertEqual(len(item.queue.get_nowait()),INPUT_BLOCK)
        item._fail.assert_called_once()

    def test_snapshot_catches_up_and_deduplicates(self):
        item=cache();first=dict(type='pmt',components=[])
        item.accept(first);item.accept(first)
        self.assertEqual(item.sequence,1)
        self.assertEqual(item.snapshot(0)['events'],[first])
        self.assertEqual(item.snapshot(1)['events'],[])
        for n in range(600):item.accept(dict(type='pcr',pcrBase=n,pcrExtension=0))
        snap=item.snapshot(1)
        self.assertTrue(snap['reset']);self.assertEqual(len(snap['events']),2)
        self.assertLessEqual(len(item.ring),512)

    def test_new_carousel_version_discards_stale_modules(self):
        item=cache();module=dict(type='moduleDownloaded',componentId=64,moduleId=1,version=1,dataEventId=2,files=[])
        item.accept(module)
        item.accept(dict(type='moduleListUpdated',componentId=64,dataEventId=2,modules=[dict(id=1,version=2,size=100)]))
        self.assertNotIn(module,item.snapshot()['events'])
        item.accept({**module,'version':2});self.assertEqual(len(item.snapshot()['events']),2)
        self.assertEqual(item.cache_bytes,sum(e[2] for e in item.cache.values()))

    def test_payload_limits_and_unrecognized_messages(self):
        item=cache();item.accept(dict(type='videoStreamUrl',videoStreamUrl='http://not-allowed.invalid'))
        self.assertEqual(item.sequence,0)
        with patch('datacast.MAX_BYTES',20),self.assertRaises(ValueError):
            item.accept(dict(type='programInfo',eventName='a'*100))

    def test_native_caption_playlist_has_matching_media_window_and_clear_times(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            (folder/'index.m3u8').write_text('#EXTM3U\n#EXT-X-VERSION:7\n#EXT-X-TARGETDURATION:3\n#EXT-X-MEDIA-SEQUENCE:8\n#EXT-X-MAP:URI="init.mp4"\n#EXTINF:2.002,\nseg00000008.m4s\n#EXTINF:2.002,\nseg00000009.m4s\n')
            caption=Mock();caption.snapshot.return_value=dict(layout='ja-zh',events=[dict(id=1,start=16.016,end=17.3,japanese='日本\n字幕',chinese='<中文>'),dict(id=2,start=17.3,end=18,japanese='',chinese='')])
            item=SimpleNamespace(folder=folder,captions=caption)
            playlist=hls_captions.media(item,'captions.m3u8').decode()
            self.assertIn('#EXT-X-MEDIA-SEQUENCE:8',playlist);self.assertIn('#EXTINF:2.002,\ncaption00000008.vtt',playlist);self.assertNotIn('#EXT-X-MAP:',playlist)
            vtt=hls_captions.media(item,'caption00000008.vtt').decode()
            self.assertIn('00:00:16.016 --> 00:00:17.300',vtt);self.assertIn('<c.tao-original>日本 字幕</c>\n<c.tao-translation>&lt;中文&gt;</c>',vtt)
            self.assertIn('MPEGTS:0',vtt)
            self.assertEqual(hls_captions.media(item,'captions.vtt').decode(),vtt)
            with self.assertRaises(FileNotFoundError):hls_captions.media(item,'caption00000007.vtt')
            master=hls_captions.master(b'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=2000000,CODECS="hvc1.1.6.L120.90,mp4a.40.2"\nindex.m3u8\n').decode()
            self.assertIn('CODECS="hvc1.1.6.L120.90,mp4a.40.2",SUBTITLES="tao-captions"',master)
            self.assertIn('URI="captions.m3u8"',master)


class DataAccessTests(unittest.TestCase):
    setUpClass=classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(base.AccessTests.tearDownClass.__func__)
    setUp=base.AccessTests.setUp
    tearDown=base.AccessTests.tearDown
    request=base.AccessTests.request

    def test_recording_uses_file_bytes_without_live_mux_fallback_and_retains_acl(self):
        item=SimpleNamespace(owner='account:viewer',channel=CHANNEL,datacast=None,
                             recording={'id':'b'*32},output={},closed=False)
        app.SESSIONS[CHANNEL]=item
        decoder=Mock();decoder.snapshot.return_value=dict(events=[],sequence=0)
        with patch.object(app,'datacast_available',return_value=True),patch.object(app,'DatacastSession',return_value=decoder) as create,patch.object(app,'data_broadcast_source') as live:
            command=dict(id=CHANNEL,action='start')
            self.assertEqual(self.request('/api/data-broadcast',command)[0],401)
            self.assertEqual(self.request('/api/data-broadcast',command,user='other')[0],404)
            create.assert_not_called()
            self.assertEqual(self.request('/api/data-broadcast',command,user='viewer')[0],200)
            create.assert_called_once_with(fallback=None,identity=None)
            self.access.config['accounts'][1]['channel_access']=dict(mode='selected',scope=app.visibility_scope(),tags=[],channels=[],excluded=[])
            self.assertEqual(self.request('/api/data-broadcast/'+CHANNEL,user='viewer')[0],404)
            self.assertEqual(self.request('/api/data-broadcast',command,user='viewer')[0],404)
            live.assert_not_called()

    def test_mheg_remote_requires_playback_owner_and_current_channel_grant(self):
        decoder=Mock()
        item=SimpleNamespace(owner='account:viewer',channel=CHANNEL,datacast=decoder,output={},closed=False)
        app.SESSIONS[CHANNEL]=item
        command=dict(id=CHANNEL,action='key',key=22)
        self.assertEqual(self.request('/api/data-broadcast',command)[0],401)
        self.assertEqual(self.request('/api/data-broadcast',command,user='other')[0],404)
        decoder.key.assert_not_called()
        self.assertEqual(self.request('/api/data-broadcast',command,user='viewer')[0],200)
        decoder.key.assert_called_once_with(22)
        self.access.config['accounts'][1]['channel_access']=dict(mode='selected',scope=app.visibility_scope(),tags=[],channels=[],excluded=[])
        self.assertEqual(self.request('/api/data-broadcast',command,user='viewer')[0],404)
        self.assertEqual(decoder.key.call_count,1)

    def test_decoder_ownership_authentication_and_channel_revocation(self):
        decoder=Mock();decoder.snapshot.return_value=dict(events=[],sequence=0)
        item=SimpleNamespace(owner='account:viewer',channel=CHANNEL,datacast=None,output={},closed=False)
        app.SESSIONS[CHANNEL]=item
        with patch.object(app,'datacast_available',return_value=True),patch.object(app,'DatacastSession',return_value=decoder):
            self.assertEqual(self.request('/api/data-broadcast',dict(id=CHANNEL,action='start'))[0],401)
            self.assertEqual(self.request('/api/data-broadcast',dict(id=CHANNEL,action='start'),user='other')[0],404)
            self.assertEqual(self.request('/api/data-broadcast',dict(id=CHANNEL,action='start'),user='viewer')[0],200)
            self.assertIs(item.datacast,decoder)
            self.assertEqual(self.request('/api/data-broadcast/'+CHANNEL,user='other')[0],404)
            self.assertEqual(self.request('/api/data-broadcast/'+CHANNEL,user='viewer')[0],200)
            self.access.config['accounts'][1]['channel_access']=dict(mode='selected',scope=app.visibility_scope(),tags=[],channels=[],excluded=[])
            self.assertEqual(self.request('/api/data-broadcast/'+CHANNEL,user='viewer')[0],404)
            self.assertEqual(self.request('/api/data-broadcast',dict(id=CHANNEL,action='start'),user='viewer')[0],404)
        self.assertEqual(self.request('/bml-frame.html')[0],401)

    def test_native_vtt_requires_existing_media_token_and_rejects_revoked_channel(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory);(folder/'index.m3u8').write_text('#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:2,\nseg00000000.m4s\n')
            captions=Mock();captions.snapshot.return_value=dict(events=[])
            item=Mock(folder=folder,owner='account:viewer',channel=CHANNEL,media_token='e'*48,captions=captions)
            app.SESSIONS[CHANNEL]=item
            path='/hls/'+CHANNEL+'/'+'e'*48+'/'
            self.assertEqual(self.request(path+'captions.m3u8')[0],200)
            self.assertEqual(self.request(path+'captions.vtt')[0],200)
            self.assertEqual(self.request(path+'caption00000000.vtt')[2]['Content-Type'],'text/vtt; charset=utf-8')
            self.assertEqual(self.request('/hls/'+CHANNEL+'/'+'f'*48+'/captions.m3u8')[0],404)
            self.assertEqual(self.request('/hls/'+CHANNEL+'/captions.m3u8',user='other')[0],404)
            self.access.config['accounts'][1]['channel_access']=dict(mode='selected',scope=app.visibility_scope(),tags=[],channels=[],excluded=[])
            self.assertEqual(self.request(path+'captions.m3u8')[0],404)


class RecoveryTests(unittest.TestCase):
    @staticmethod
    def identity_nodes(identities):
        def node(**values):
            return dict(entries=[dict(params=[dict(id=k,value=v) for k,v in values.items()])])
        nodes=[node(services=[format(i+1,'032x') for i in range(len(identities))])]
        for sid,onid,tsid in identities:
            nodes.extend([node(sid=sid,multiplex_uuid='f'*32),node(onid=onid,tsid=tsid)])
        return nodes

    def test_duplicate_tuner_mappings_require_the_same_complete_identity_without_mux_access(self):
        item=SimpleNamespace(channel='a'*32,connection={'url':'https://tvh.example'})
        for count in [1,2,8]:
            with self.subTest(count=count),patch.object(app,'tvh_json',side_effect=self.identity_nodes([(83,32766,1)]*count)) as api,patch.object(app,'upstream') as upstream:
                self.assertEqual(app.data_broadcast_identity(item),dict(serviceId=83,networkId=32766,transportId=1))
                self.assertEqual(api.call_count,1+2*count)
                self.assertTrue(all(call.kwargs['connection'] is item.connection for call in api.call_args_list))
                upstream.assert_not_called()

    def test_different_or_incomplete_identities_never_select_a_candidate(self):
        item=SimpleNamespace(channel='a'*32,connection={})
        invalid=[(84,32766,1),(83,32767,1),(83,32766,2),(True,32766,1),(0,32766,1),
                 (83,None,1),(83,True,1),(83,32766,'1'),(83,65536,1),(83,32766,-1)]
        for identity in invalid:
            with self.subTest(identity=identity),patch.object(app,'tvh_json',side_effect=self.identity_nodes([(83,32766,1),identity])),patch.object(app,'upstream') as upstream:
                with self.assertRaises(app.DataSourceError):app.data_broadcast_identity(item)
                upstream.assert_not_called()

    def test_identity_mapping_is_bounded_and_rejects_untrusted_references_before_loading_services(self):
        item=SimpleNamespace(channel='a'*32,connection={})
        for services in [[],['b'*32]*9,['https://untrusted.example/'],['b'*32,False],'b'*32]:
            response=dict(entries=[dict(params=[dict(id='services',value=services)])])
            with self.subTest(services=services),patch.object(app,'tvh_json',return_value=response) as api,patch.object(app,'upstream') as upstream:
                with self.assertRaises(app.DataSourceError):app.data_broadcast_identity(item)
                self.assertEqual(api.call_count,1);upstream.assert_not_called()

    def test_mheg_uses_separate_identity_lookup_and_discards_late_identity(self):
        from datacast import DataReceiver
        class Engine:
            def __init__(self):self.sent=[]
            def send(self,message):self.sent.append(message)
            def close(self):pass
        identity=Mock(return_value=dict(serviceId=83,networkId=32766,transportId=1))
        for late in [False,True]:
            with self.subTest(late=late),patch('datacast.DatacastSession'),patch('datacast.MhegSession',Engine),patch('datacast.threading.Thread') as thread:
                receiver=DataReceiver(identity=identity);receiver.fallback=Mock(side_effect=AssertionError('must not resolve/open a mux'))
                receiver._mheg_service(dict(type='service',serviceId=1,transportId=1),{1001:{}})
                engine=receiver.decoder
                if late:receiver.close()
                thread.call_args.kwargs['target']()
                self.assertEqual(len(engine.sent),1 if late else 2)
                if not late:self.assertEqual(engine.sent[-1]['serviceId'],83)
                receiver.fallback.assert_not_called();receiver.close()

    def test_identity_lookup_errors_do_not_expose_upstream_credentials(self):
        from datacast import DataReceiver
        identity=Mock(side_effect=RuntimeError('https://tvh.example/?auth=fixture-secret'))
        with patch('datacast.DatacastSession'),patch('datacast.MhegSession') as engine,patch('datacast.threading.Thread') as thread:
            receiver=DataReceiver(identity=identity)
            receiver._mheg_service(dict(type='service',serviceId=1),{1001:{}})
            thread.call_args.kwargs['target']()
            self.assertIn('could not resolve',receiver.error)
            self.assertNotIn('fixture-secret',receiver.error)
            self.assertNotIn('https:',receiver.error)
            receiver.close()

    def test_diagnostics_distinguish_arib_subtitles_from_bml_components(self):
        item=cache()
        item.accept(dict(type='pmt',components=[dict(pid=278,streamType=6,dataComponentId=8)]))
        self.assertTrue(item.diagnostics()['pmt']);self.assertFalse(item.diagnostics()['bml_component'])
        item.accept(dict(type='pmt',components=[dict(pid=1297,streamType=13,dataComponentId=12)]))
        self.assertTrue(item.diagnostics()['bml_component'])

    def test_mux_resolution_is_bound_to_the_playback_channel_and_connection(self):
        connection=dict(url='http://fixture.test:9981',username='fixture')
        item=SimpleNamespace(channel='a'*32,connection=connection)
        nodes=[dict(entries=[dict(params=[dict(id='services',value=['b'*32])])]),dict(entries=[dict(params=[dict(id='multiplex_uuid',value='c'*32),dict(id='sid',value=1040)])])]
        with patch.object(app,'tvh_json',side_effect=nodes) as api,patch.object(app,'upstream') as upstream:
            factory,sid=app.data_broadcast_source(item);factory()
            self.assertEqual(sid,1040)
            self.assertEqual(api.call_args_list[0].args,('/api/idnode/load',{'uuid':'a'*32}))
            self.assertIs(api.call_args_list[0].kwargs['connection'],connection)
            upstream.assert_called_once_with('/stream/mux/'+'c'*32,{'pids':'all','weight':5},timeout=12,connection=connection)

    def test_mheg_identity_recovers_original_sid_onid_and_tsid_without_opening_a_mux(self):
        item=SimpleNamespace(channel='a'*32,connection={})
        nodes=[dict(entries=[dict(params=[dict(id='services',value=['b'*32])])]),
               dict(entries=[dict(params=[dict(id='multiplex_uuid',value='c'*32),dict(id='sid',value=83)])]),
               dict(entries=[dict(params=[dict(id='onid',value=32766),dict(id='tsid',value=1)])])]
        with patch.object(app,'tvh_json',side_effect=nodes) as api,patch.object(app,'upstream') as upstream:
            factory,sid=app.data_broadcast_source(item)
            self.assertEqual(factory.mheg_identity(),dict(serviceId=83,networkId=32766,transportId=1))
            self.assertEqual(sid,83)
            self.assertEqual(api.call_args_list[-1].args,('/api/idnode/load',{'uuid':'c'*32}))
            upstream.assert_not_called()

    def test_ambiguous_or_invalid_service_mapping_cannot_select_another_programme(self):
        item=SimpleNamespace(channel='a'*32,connection={})
        for services in [[],['b'*32,'c'*32],['http://untrusted.invalid/']]:
            with self.subTest(services=services),patch.object(app,'tvh_json',return_value=dict(entries=[dict(params=[dict(id='services',value=services)])])) as api,patch.object(app,'upstream') as upstream:
                with self.assertRaises(ValueError):app.data_broadcast_source(item)
                upstream.assert_not_called();self.assertEqual(api.call_count,1)

        for sid in [True,0,-1,65536,'1040']:
            nodes=[dict(entries=[dict(params=[dict(id='services',value=['b'*32])])]),dict(entries=[dict(params=[dict(id='multiplex_uuid',value='c'*32),dict(id='sid',value=sid)])])]
            with self.subTest(sid=sid),patch.object(app,'tvh_json',side_effect=nodes),patch.object(app,'upstream') as upstream:
                with self.assertRaises(ValueError):app.data_broadcast_source(item)
                upstream.assert_not_called()

    def test_receiver_replaces_decoder_for_exact_service_and_does_not_mix_ts_feeds(self):
        from datacast import DataReceiver
        class Decoder:
            def __init__(self,service_id=None):self.sid=service_id;self.error=None;self.blocks=[];self.closed=False
            def push(self,b):self.blocks.append(b)
            def diagnostics(self):return dict(pmt=True,bml_component=self.sid is not None,modules=137 if self.sid else 0,carousel=bool(self.sid),input_bytes=sum(map(len,self.blocks)))
            def snapshot(self,after=0):return dict(events=[],sequence=7,reset=True,error=False,status='received')
            def close(self):self.closed=True
        class Source:
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self,n):receiver.closed.set();return b'raw-mux'
        with patch('datacast.DatacastSession',side_effect=Decoder),patch('datacast.threading.Thread'):
            receiver=DataReceiver(fallback=lambda:(Source,1040));old=receiver.decoder
            receiver.push(b'channel');receiver._original_mux();receiver.push(b'late-channel')
            self.assertEqual(old.blocks,[b'channel']);self.assertTrue(old.closed)
            self.assertEqual(receiver.decoder.sid,1040);self.assertEqual(receiver.decoder.blocks,[b'raw-mux'])
            state=receiver.snapshot();self.assertEqual(state['generation'],2);self.assertEqual(state['source'],'original_mux');self.assertFalse(state['error'])

    def test_recovery_errors_never_expose_upstream_urls_or_credentials(self):
        from datacast import DataReceiver
        decoder=Mock();decoder.snapshot.return_value=dict(events=[],error=False,status='waiting');decoder.diagnostics.return_value=dict(pmt=True,bml_component=False,modules=0)
        for error in (RuntimeError,ValueError):
            def fail():raise error('http://fixture.invalid/?auth=private-credential')
            with self.subTest(error=error),patch('datacast.DatacastSession',return_value=decoder),patch('datacast.threading.Thread'):
                receiver=DataReceiver(fallback=fail);receiver._original_mux();state=receiver.snapshot()
                self.assertTrue(state['error']);self.assertNotIn('credential',state['status']);self.assertNotIn('http://',state['status']);receiver.close()
