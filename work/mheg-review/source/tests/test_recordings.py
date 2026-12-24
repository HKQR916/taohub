import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from unittest.mock import Mock
from types import SimpleNamespace
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import recordings
from test_access import app, account, authorization, CHANNEL
from access import Access, default_channel_access

RECORDING='b'*32
OTHER='c'*32
RAW=dict(uuid=RECORDING,channel=CHANNEL,channelname='Test channel',disp_title='Programme',disp_description='Description',start_real=100,stop_real=160,duration=60,filesize=200000,sched_status='completed',fileremoved=False,filename='/private/file.ts',url='https://private.invalid/secret',owner='private-user')

class CatalogueTests(unittest.TestCase):
    def test_completed_metadata_only_and_pagination(self):
        pages=[]
        def tvh(path,params,connection=None):
            pages.append(params['start'])
            return {'entries':[RAW] if params['start']==0 else [],'total':501}
        result=recordings.catalogue(tvh,{})
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['duration'],60)
        self.assertFalse({'filename','url','owner'}&set(result[0]))
        self.assertEqual(pages,[0,1])
        for change in [dict(fileremoved=True),dict(status='File missing'),dict(sched_status='recording'),dict(filesize=0),dict(filesize=None),dict(uuid='../escape')]:
            self.assertEqual(recordings.catalogue(lambda *a,**k:{'entries':[{**RAW,**change}],'total':1},{}),[])
        malformed=recordings.catalogue(lambda *a,**k:{'entries':[{**RAW,'start_real':None,'stop_real':'bad','duration':None,'filesize':'200000'}],'total':'1'},{})
        self.assertEqual(len(malformed),1);self.assertEqual(malformed[0]['duration'],1)
        def forbidden(*a,**k):
            raise HTTPError('https://tvh.example/api/dvr/entry/grid_finished',403,'Forbidden',{},None)
        with self.assertRaisesRegex(ValueError,'Tvheadend denied DVR access'):
            recordings.catalogue(forbidden,{})

    def test_bridge_range_requests_and_unpredictable_path(self):
        payload=b'0123456789';calls=[]
        class Response(io.BytesIO):
            status=206
            headers={'Content-Length':'4','Content-Range':'bytes 3-6/10','Accept-Ranges':'bytes'}
        def opener(path,**kwargs):
            calls.append((path,kwargs));return Response(payload[3:7])
        bridge=recordings.SourceBridge(opener,RECORDING)
        try:
            with urlopen(Request(bridge.url,headers={'Range':'bytes=3-6'})) as response:
                self.assertEqual(response.status,206);self.assertEqual(response.read(),b'3456')
                self.assertEqual(response.headers['Content-Range'],'bytes 3-6/10')
            self.assertEqual(calls[0][0],'/dvrfile/'+RECORDING)
            self.assertEqual(calls[0][1]['headers'],{'Range':'bytes=3-6'})
            with self.assertRaises(HTTPError) as error:urlopen(bridge.url+'/wrong')
            self.assertEqual(error.exception.code,404)
            with self.assertRaises(HTTPError) as error:urlopen(Request(bridge.url,headers={'Range':'bytes=0-1,3-4'}))
            self.assertEqual(error.exception.code,416)
        finally:bridge.close();bridge.close()

    def test_bridge_observes_only_delivered_bounded_recording_bytes(self):
        payload = b'original-ts-data' * 10000
        observed = []; reads = []; complete = threading.Event(); calls = []
        class Response(io.BytesIO):
            status = 200
            headers = {'Content-Length': str(len(payload))}
            def read(self, size=-1):
                reads.append(size)
                return super().read(size)
        def opener(*args, **kwargs):
            calls.append(kwargs)
            return Response(payload)
        def observe(block):
            observed.append(block)
            if sum(map(len, observed)) == len(payload): complete.set()
        allowed = [True]
        bridge = recordings.SourceBridge(opener, RECORDING, allowed=lambda: allowed[0])
        bridge.on_chunk = observe
        try:
            with urlopen(Request(bridge.url, method='HEAD')) as response:
                self.assertEqual(response.read(), b'')
            self.assertEqual(observed, [])
            with urlopen(bridge.url) as response: self.assertEqual(response.read(), payload)
            self.assertTrue(complete.wait(1))
            self.assertEqual(b''.join(observed), payload)
            self.assertTrue(all(0 < size <= 65536 for size in reads))
            allowed[0] = False
            previous_calls = len(calls)
            with self.assertRaises(HTTPError) as error: urlopen(bridge.url)
            self.assertEqual(error.exception.code, 404)
            self.assertEqual(len(calls), previous_calls)
        finally: bridge.close()
        self.assertIsNone(bridge.on_chunk)

    def test_recording_receiver_failure_cannot_break_video_transfer(self):
        decoder = Mock(); decoder.push.side_effect = ValueError('untrusted input')
        item = SimpleNamespace(datacast=decoder, closed=False, recording_data_ready=False)
        recordings.push_data(item, b'bootstrap bytes before seek completes')
        decoder.push.assert_not_called()
        item.recording_data_ready = True
        recordings.push_data(item, b'original recording data')
        self.assertIn('Recording data broadcast decoding failed', decoder.error)
        decoder.close.assert_called_once()
        decoder.reset_mock(); item.closed = True
        recordings.push_data(item, b'after stop')
        decoder.push.assert_not_called()
        item.closed = False; item.datacast = None
        recordings.push_data(item, b'while data is disabled')

class RecordingAccessTests(unittest.TestCase):
    def setUp(self):
        self.data=tempfile.TemporaryDirectory();self.access=Access(Path(self.data.name))
        rule={**default_channel_access(),'mode':'selected','scope':app.visibility_scope(),'channels':[CHANNEL]}
        self.access.config.update(enabled=True,accounts=[{**account('viewer'), 'channel_access':rule}],revision=7)
        self.access_patch=patch.object(app,'ACCESS',self.access);self.access_patch.start()
        self.channels_patch=patch.object(app,'channels',return_value=[{'id':CHANNEL,'tags':[]},{'id':OTHER,'tags':[]}]);self.channels_patch.start()
        self.api_patch=patch.object(app,'tvh_json',return_value={'entries':[RAW,{**RAW,'uuid':'d'*32,'channel':OTHER}],'total':2});self.api_patch.start()
        self.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);threading.Thread(target=self.server.serve_forever,daemon=True).start();self.url='http://127.0.0.1:'+str(self.server.server_port)
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.api_patch.stop();self.channels_patch.stop();self.access_patch.stop();self.data.cleanup()
    def test_catalogue_hides_unauthorized_recordings_and_requires_login(self):
        with self.assertRaises(HTTPError) as error:urlopen(self.url+'/api/recordings')
        self.assertEqual(error.exception.code,401)
        with urlopen(Request(self.url+'/api/recordings',headers={'Authorization':authorization('viewer')})) as response:
            data=json.load(response)
        self.assertEqual([r['id'] for r in data['recordings']],[RECORDING])
        handler=app.Handler.__new__(app.Handler);handler.principal={'channel_access':{**default_channel_access(),'mode':'selected','scope':app.visibility_scope(),'tags':['jp']}}
        with patch.object(app,'channels',return_value=[{'id':CHANNEL,'tags':['jp']} ]):
            self.assertTrue(handler.recording_allowed({'channel':CHANNEL}))
            self.assertFalse(handler.recording_allowed({'channel':OTHER}))
            self.assertFalse(handler.recording_allowed({'channel':None}))
    def test_direct_play_denied_before_source_is_opened(self):
        request=Request(self.url+'/api/recordings/play',data=json.dumps({'recording':'d'*32}).encode(),headers={'Authorization':authorization('viewer'),'Content-Type':'application/json'})
        import sys
        with patch.dict(sys.modules,{app.__name__:app}),patch('recordings.SourceBridge') as source:
            with self.assertRaises(HTTPError) as error:urlopen(request)
            self.assertEqual(error.exception.code,403);source.assert_not_called()

    def test_original_download_requires_login_and_channel_access(self):
        import sys
        with patch.dict(sys.modules,{app.__name__:app}),patch.object(app,'upstream') as source:
            for identity,headers,code in [(RECORDING,{},401),('d'*32,{'Authorization':authorization('viewer')},403)]:
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(self.url+'/api/recordings/download?recording='+identity,headers=headers))
                self.assertEqual(error.exception.code,code)
            source.assert_not_called()

    def test_original_download_streams_bounded_blocks_and_supports_range_head(self):
        import sys
        payload=b'x'*150000;reads=[];head_reads=[];calls=[]
        class Response(io.BytesIO):
            status=200
            headers={'Content-Length':str(len(payload)),'Content-Disposition':'attachment; filename="original.mkv"'}
            def read(self,size=-1):
                self.assert_bounded(size);reads.append(size)
                if getattr(self,'head_request',False):head_reads.append(size)
                return super().read(size)
            @staticmethod
            def assert_bounded(size):
                if not 0<size<=65536:raise AssertionError('Unbounded recording download')
        class Partial(Response):
            status=206
            headers={'Content-Length':'4','Content-Range':'bytes 3-6/150000','Content-Type':'video/mp2t'}
        def source(path,**kwargs):
            calls.append((path,kwargs));response=Partial(b'abcd') if kwargs['headers'] else Response(payload)
            response.head_request=kwargs.get('method')=='HEAD';return response
        headers={'Authorization':authorization('viewer')}
        with patch.dict(sys.modules,{app.__name__:app}),patch.object(app,'upstream',side_effect=source):
            with urlopen(Request(self.url+'/api/recordings/download?recording='+RECORDING,headers=headers)) as response:
                self.assertEqual(response.read(),payload)
                self.assertIn('filename*=UTF-8\'\'Programme.mkv',response.headers['Content-Disposition'])
                self.assertEqual(response.headers['Content-Type'],'application/octet-stream')
                self.assertEqual(response.headers['Cache-Control'],'no-store')
                self.assertNotIn('/private/',str(response.headers))
            self.assertTrue(reads);reads.clear()
            with urlopen(Request(self.url+'/api/recordings/download?recording='+RECORDING,headers={**headers,'Range':'bytes=3-6'})) as response:
                self.assertEqual(response.status,206);self.assertEqual(response.read(),b'abcd')
                self.assertEqual(response.headers['Content-Range'],'bytes 3-6/150000')
            reads.clear()
            with urlopen(Request(self.url+'/api/recordings/download?recording='+RECORDING,headers=headers,method='HEAD')) as response:
                self.assertEqual(response.read(),b'');self.assertEqual(response.headers['Content-Length'],str(len(payload)))
            self.assertFalse(head_reads);self.assertEqual(calls[-1][1]['method'],'HEAD')
            self.assertEqual(calls[1][1]['headers'],{'Range':'bytes=3-6'})
            self.assertEqual(calls[0][0],'/dvrfile/'+RECORDING)
            count=len(calls)
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(self.url+'/api/recordings/download?recording='+RECORDING,headers={**headers,'Range':'bytes=0-1,3-4'}))
            self.assertEqual(error.exception.code,416);self.assertEqual(count,len(calls))

    def test_download_filename_cannot_inject_headers_or_paths(self):
        import sys
        class Response(io.BytesIO):
            status=200
            headers={'Content-Length':'0','Content-Disposition':'attachment; filename="private.exe"','Content-Type':'video/mp2t'}
        with patch.dict(sys.modules,{app.__name__:app}),patch.object(app,'tvh_json',return_value={'entries':[{**RAW,'disp_title':'../番組\r\nInjected: yes'}],'total':1}),patch.object(app,'upstream',return_value=Response(b'')):
            with urlopen(Request(self.url+'/api/recordings/download?recording='+RECORDING,headers={'Authorization':authorization('viewer')})) as response:
                disposition=response.headers['Content-Disposition']
                self.assertIn('filename*=UTF-8',disposition);self.assertIn('.ts',disposition)
                self.assertNotIn('private.exe',disposition);self.assertNotIn('%0A',disposition);self.assertNotIn('%2F',disposition)
                self.assertIsNone(response.headers['Injected'])

    def test_recording_track_detection_obeys_channel_access(self):
        request=Request(self.url+'/api/recordings/tracks?recording='+'d'*32,headers={'Authorization':authorization('viewer')})
        import sys
        with patch.dict(sys.modules,{app.__name__:app}),patch('recordings.SourceBridge') as source:
            with self.assertRaises(HTTPError) as error:urlopen(request)
            self.assertEqual(error.exception.code,403);source.assert_not_called()

    def test_recording_preferences_are_account_scoped_and_require_recording_access(self):
        import sys
        with patch.dict(sys.modules,{app.__name__:app}):
            request=Request(self.url+'/api/recordings/preferences',data=json.dumps({'recording':RECORDING,'settings':{'codec':'h265','bitrate_kbps':1500}}).encode(),headers={'Authorization':authorization('viewer'),'Content-Type':'application/json'})
            with urlopen(request) as response:self.assertEqual(json.load(response)['settings']['codec'],'h265')
            with urlopen(Request(self.url+'/api/recordings/preferences?recording='+RECORDING,headers={'Authorization':authorization('viewer')})) as response:
                self.assertEqual(json.load(response)['settings'],{'codec':'h265','bitrate_kbps':1500})
            with self.assertRaises(HTTPError) as error:urlopen(Request(self.url+'/api/recordings/preferences?recording='+'d'*32,headers={'Authorization':authorization('viewer')}))
            self.assertEqual(error.exception.code,403)

class RecordingIntegrationTests(unittest.TestCase):
    @unittest.skipUnless(__import__('shutil').which('ffmpeg') and __import__('shutil').which('ffprobe'),'FFmpeg tools required')
    def test_seekable_file_transcodes_from_offset_and_finishes_without_live_error(self):
        import subprocess,time
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);source=root/'source.ts'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=50:duration=7',
                '-f','lavfi','-i','sine=frequency=500:sample_rate=48000:duration=7',
                '-c:v','libx264','-preset','ultrafast','-g','50','-c:a','aac','-f','mpegts',str(source)],check=True,timeout=20)
            payload=source.read_bytes();requests=[]
            class FileHandler(BaseHTTPRequestHandler):
                def log_message(self,*a):pass
                def do_HEAD(self):self.do_GET()
                def do_GET(self):
                    requested=self.headers.get('Range');requests.append(requested)
                    start,end=0,len(payload)-1
                    if requested:
                        values=requested[6:].split('-');start=int(values[0]);end=min(int(values[1]),end) if values[1] else end
                    self.send_response(206 if requested else 200)
                    self.send_header('Content-Length',str(max(0,end-start+1)));self.send_header('Accept-Ranges','bytes')
                    if requested:self.send_header('Content-Range',f'bytes {start}-{end}/{len(payload)}')
                    self.end_headers()
                    if self.command!='HEAD':
                        try:self.wfile.write(payload[start:end+1])
                        except (BrokenPipeError,ConnectionResetError):pass
            http=ThreadingHTTPServer(('127.0.0.1',0),FileHandler);threading.Thread(target=http.serve_forever,daemon=True).start()
            access=Access(root/'config');access.config['enabled']=False
            handler=app.Handler.__new__(app.Handler);handler.headers={'User-Agent':'Test'};handler.principal={'owner':'test-recording','revision':access.config['revision'],'limits':{'max_sessions':3}}
            def upstream(path,headers=None,method=None,**kwargs):return urlopen(Request('http://127.0.0.1:'+str(http.server_port)+path,headers=headers or {},method=method))
            try:
                with patch.object(app,'WORK',root),patch.object(app,'ACCESS',access),patch.object(app,'upstream',side_effect=upstream),patch.object(app,'tvh_json',return_value={'entries':[{**RAW,'start_real':100,'stop_real':107,'duration':7,'filesize':len(payload)}],'total':1}),patch.object(app,'intel_bob_capability',return_value={'available':False,'bob_available':False}),patch.object(app,'CPU_PRESET','ultrafast'):
                    result=recordings.start(app,handler,{'recording':RECORDING,'offset':2})
                    item=app.SESSIONS[result['id']]
                    try:
                        # Exercise the real recording command with drifting timestamps.
                        import array, statistics
                        audio_filter=item.proc.args[item.proc.args.index('-af')+1]
                        self.assertIn('async=1:',audio_filter)
                        tone=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
                            'sine=frequency=1000:sample_rate=48000:duration=20',
                            '-af','asetpts=1.02*PTS,'+audio_filter,'-f','s16le','-'],timeout=10)
                        samples=array.array('h');samples.frombytes(tone)
                        window=samples[5*48000:15*48000]
                        crossings=[i for i in range(len(window)-1) if window[i]<=0<window[i+1]]
                        periods=[b-a for a,b in zip(crossings,crossings[1:]) if b-a<60]
                        self.assertAlmostEqual(48000/statistics.mean(periods),1000,delta=1)
                        item.proc.wait(timeout=20);status=item.status()
                        self.assertIsNone(status['error']);self.assertTrue(status['ready']);self.assertTrue(status['finished'])
                        self.assertEqual(status['offset'],2);self.assertEqual(status['recording']['id'],RECORDING)
                        streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type','-of','json',str(item.folder/'index.m3u8')]))['streams']
                        self.assertEqual({s['codec_type'] for s in streams},{'video','audio'})
                        self.assertTrue(any(r for r in requests))
                    finally:app.dispose(item.id)
            finally:http.shutdown();http.server_close()

class RecordingPolicyTests(unittest.TestCase):
    def test_account_limits_and_ios_codec_restriction_cannot_be_bypassed(self):
        from access import DEFAULT_LIMITS
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as directory:
            access=Access(Path(directory));access.config.update(enabled=True,revision=3)
            saved=access.transcoding_defaults()
            access.transcoding_defaults({'revision':saved['revision'],'settings':{**saved['settings'],'cpu_preset':'fast','vaapi_quality':4}})
            policy={**DEFAULT_LIMITS,'max_bitrate_kbps':1500,'max_height':576,'max_fps':25,'max_sessions':1,'codecs':['h265']}
            handler=app.Handler.__new__(app.Handler);handler.headers={'User-Agent':'Desktop test'}
            handler.principal={'owner':'account:test','revision':3,'limits':policy}
            info=dict(has_video=True,has_audio=True,audio_only=False,audio_tracks=1,subtitles=[],width=1920,height=1080,source_frame_rate='25',interlaced=True,scan_known=True)
            calls=[]
            class Playback:
                def __init__(self,*args,**kwargs):self.id='f'*32;calls.append(kwargs)
            with patch.object(app,'ACCESS',access),patch.object(app,'SESSIONS',{}),patch.object(app,'Playback',Playback),patch.object(app,'intel_bob_capability',return_value={'available':False}),patch.object(app,'tvh_json',return_value={'entries':[RAW],'total':1}),patch('recordings.inspect_source',return_value=info),patch('recordings.SourceBridge') as bridge:
                data=recordings.start(app,handler,{'recording':RECORDING})
                args=calls[0]
                self.assertEqual(args['frame_rate'],'25');self.assertEqual(args['codec'],'h265');self.assertEqual(args['bitrate_kbps'],1500);self.assertEqual(args['max_height'],576)
                self.assertEqual((args['cpu_preset'],args['vaapi_quality']),('fast',4))
                with self.assertRaisesRegex(ValueError,'simultaneous playback limit'):
                    recordings.start(app,handler,{'recording':RECORDING})
                self.assertEqual(len(calls),1)
                app.SESSIONS.clear();handler.headers={'User-Agent':'iPhone'}
                with self.assertRaisesRegex(app.ChannelAccessDenied,'does not allow H.264'):
                    recordings.start(app,handler,{'recording':RECORDING})
                self.assertEqual(len(calls),1);self.assertGreaterEqual(bridge.return_value.close.call_count,2)
                app.SESSIONS.clear()
                recordings.start(app,handler,dict(recording=RECORDING,codec='audio',audio_bitrate_kbps=64))
                self.assertEqual((calls[-1]['mode'],calls[-1]['bitrate_kbps']),('audio',64))
                self.assertIsNone(calls[-1]['subtitle']);self.assertIsNone(calls[-1]['translation']);self.assertIsNone(calls[-1]['processing'])


class RecordingSharedOptionsTests(unittest.TestCase):
    def test_shared_playback_options_validate_audio_codec_subtitle_and_translation(self):
        from access import DEFAULT_LIMITS
        info=dict(has_video=True,has_audio=True,audio_only=False,audio_tracks=2,subtitles=[dict(index=0,stream_index=2,language='jpn',codec='arib_caption',canvas=None)],width=1920,height=1080,source_frame_rate='30000/1001',interlaced=True,scan_known=True)
        with tempfile.TemporaryDirectory() as directory:
            access=Access(Path(directory));access.config['enabled']=True
            principal={'limits':{**DEFAULT_LIMITS,'max_bitrate_kbps':3000}}
            body=dict(mode='cpu',deinterlacer='yadif',codec='h265',bitrate_kbps=6000,frame_rate='auto',audio=1,subtitle='auto',subtitle_translation='bilingual',compatibility='standard')
            with patch.object(app,'ACCESS',access),patch.object(app,'intel_bob_capability',return_value={'available':False}),patch.object(app,'arib_decoder_available',return_value=True),patch.object(app.TRANSLATION,'snapshot',return_value={'active':True}),patch.object(app.TRANSLATION,'runtime_private',return_value=(12,{'default_mode':'original'})):
                options=app.playback_options(body,info,principal,{'User-Agent':'Test'})
                self.assertEqual(options['codec'],'h265');self.assertEqual(options['bitrate_kbps'],3000)
                self.assertEqual(options['audio'],1);self.assertEqual(options['subtitle'],0)
                self.assertEqual(options['frame_rate'],'60000/1001');self.assertEqual(options['deinterlacer'],'yadif')
                self.assertEqual(options['translation'],(12,{'default_mode':'original','source_language':'ja'}))
                english={**info,'subtitles':[dict(index=0,stream_index=None,language='eng',codec='eia_608',cc_service=1,canvas=None)]}
                with patch.object(app.atsc,'available',return_value=True):
                    cc=app.playback_options(body,english,principal,{'User-Agent':'Test'})
                self.assertEqual(cc['translation'],(12,{'default_mode':'original','source_language':'en'}))
                self.assertEqual(cc['closed_caption'],{'codec':'eia_608','cc_service':1})
                for changes in [dict(audio=2),dict(subtitle=4),dict(codec='invalid'),dict(deinterlacer='invalid'),dict(subtitle_translation='invalid')]:
                    with self.assertRaises(ValueError):app.playback_options({**body,**changes},info,principal,{})

class RecordingDurationTests(unittest.TestCase):
    def test_measured_file_duration_overrides_stale_dvr_duration_without_mutation(self):
        row={'id':RECORDING,'duration':4110}
        result=recordings.resolved_recording(row,{'recording_duration':14287.528})
        self.assertEqual(result['duration'],14287.528)
        self.assertEqual(result['reported_duration'],4110)
        self.assertEqual(row,{'id':RECORDING,'duration':4110})
        for value in (None,True,False,'900',0,-1,float('nan'),float('inf'),604801):
            with self.subTest(value=value):self.assertEqual(recordings.resolved_recording(row,{'recording_duration':value}),row)

    def test_probe_exposes_only_valid_bounded_format_duration(self):
        import subprocess
        metadata={'streams':[{'index':0,'codec_type':'video','codec_name':'h264','width':320,'height':180,'r_frame_rate':'25/1'}]}
        for value,expected in [('14287.528',14287.528),('NaN',None),('inf',None),('bad',None),('-3',None),('604801',None)]:
            with self.subTest(value=value),patch.object(recordings.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps({**metadata,'format':{'duration':value}}).encode())):
                info=recordings.inspect_source(app,SimpleNamespace(url='http://127.0.0.1/example'))
                self.assertEqual(info.get('recording_duration'),expected)

    def test_seek_uses_file_duration_and_rejects_out_of_range_before_encoder(self):
        created=[]
        class Playback:
            def __init__(self,*args,**kwargs):self.id='e'*32;created.append(self)
        with tempfile.TemporaryDirectory() as directory:
            access=Access(Path(directory));access.config['enabled']=False
            handler=SimpleNamespace(principal={'owner':'fixture','revision':access.config['revision'],'limits':{'max_sessions':3}},headers={},recording_allowed=lambda row:True,source_access_allowed=lambda:True)
            with patch.object(app,'ACCESS',access),patch.object(app,'SESSIONS',{}),patch.object(app,'Playback',Playback),patch.object(app,'tvh_json',return_value={'entries':[RAW],'total':1}),patch.object(app,'playback_options',return_value={}),patch.object(recordings,'source_tracks',return_value={'recording_duration':120}),patch.object(recordings,'SourceBridge') as bridge:
                result=recordings.start(app,handler,{'recording':RECORDING,'offset':90})
                self.assertEqual(result['offset'],90)
                self.assertEqual(result['recording']['duration'],120)
                self.assertEqual(result['recording']['reported_duration'],60)
                self.assertEqual(len(created),1)
                with self.assertRaisesRegex(ValueError,'recording position'):recordings.start(app,handler,{'recording':RECORDING,'offset':130})
                self.assertEqual(len(created),1);bridge.return_value.close.assert_called()
                calls=bridge.call_count
                for value in (-1,float('nan'),float('inf'),604800):
                    with self.assertRaisesRegex(ValueError,'recording position'):recordings.start(app,handler,{'recording':RECORDING,'offset':value})
                self.assertEqual(bridge.call_count,calls)

    def test_dvb_subtitle_canvas_uses_bounded_pipe_and_falls_back_on_timeout(self):
        import subprocess
        metadata={'streams':[{'index':0,'codec_type':'video','codec_name':'h264','width':1920,'height':1080,'r_frame_rate':'25/1'},
                             {'index':2,'codec_type':'subtitle','codec_name':'dvb_subtitle','tags':{'language':'chi'}}],
                  'format':{'duration':'600'}}
        dds={'packets':[{'stream_index':2,'data':'0000: 0f 14 00 01 00 05 00 07 7f 04 37'}]}
        calls=[];range_headers=[]
        class Resp(io.BytesIO):
            def __enter__(self):return self
            def __exit__(self,*args):return False
        def fake_urlopen(req,timeout=None):
            range_headers.append(req.get_header('Range'));return Resp(b'ts-sample')
        def fake_run(cmd,**kwargs):
            calls.append((cmd,kwargs))
            if len(calls)==1:return subprocess.CompletedProcess(cmd,0,json.dumps(metadata).encode())
            return subprocess.CompletedProcess(cmd,0,json.dumps(dds).encode())
        with patch.object(recordings,'urlopen',side_effect=fake_urlopen),patch.object(recordings.subprocess,'run',side_effect=fake_run):
            info=recordings.inspect_source(app,SimpleNamespace(url='http://127.0.0.1/example'))
        self.assertEqual(range_headers,['bytes=0-6291455'])
        self.assertIn('pipe:0',calls[1][0]);self.assertNotIn('-read_intervals',calls[1][0])
        self.assertEqual(calls[1][1].get('input'),b'ts-sample')
        self.assertEqual(info['subtitles'][0]['canvas'],[1920,1080])

        calls.clear()
        def fake_timeout(cmd,**kwargs):
            calls.append(cmd)
            if len(calls)==1:return subprocess.CompletedProcess(cmd,0,json.dumps(metadata).encode())
            raise subprocess.TimeoutExpired(cmd,5)
        with patch.object(recordings,'urlopen',side_effect=fake_urlopen),patch.object(recordings.subprocess,'run',side_effect=fake_timeout):
            info=recordings.inspect_source(app,SimpleNamespace(url='http://127.0.0.1/example'))
        self.assertIsNone(info['subtitles'][0]['canvas'])

    def test_recording_dvb_uses_seekable_interleaver_and_non_dvb_stays_direct(self):
        from access import DEFAULT_LIMITS
        from types import SimpleNamespace
        def fake_proc():
            return SimpleNamespace(stdin=io.BytesIO(),stdout=io.BytesIO(),poll=Mock(return_value=None),terminate=Mock(),wait=Mock(return_value=0),kill=Mock())
        with tempfile.TemporaryDirectory() as directory:
            access=Access(Path(directory));access.config.update(enabled=False,revision=1)
            handler=app.Handler.__new__(app.Handler);handler.headers={'User-Agent':'Desktop test'}
            handler.principal={'owner':'guest','revision':1,'limits':DEFAULT_LIMITS}
            dvb_info=dict(has_video=True,has_audio=True,audio_only=False,audio_tracks=1,
                          subtitles=[dict(index=0,stream_index=3,language='chi',codec='dvb_subtitle',canvas=None)],
                          width=1920,height=1080,source_frame_rate='25',interlaced=True,scan_known=True)
            arib_info={**dvb_info,'subtitles':[dict(index=0,stream_index=3,language='jpn',codec='arib_caption',canvas=None)]}
            for label,info,want_inter in (('dvb',dvb_info,True),('arib',arib_info,False)):
                with self.subTest(label=label),tempfile.TemporaryDirectory() as work:
                    remux,enc=fake_proc(),fake_proc()
                    spawned=[remux,enc] if want_inter else [enc]
                    with patch.object(app,'ACCESS',access),patch.object(app,'WORK',Path(work)),patch.object(app,'SESSIONS',{}), \
                         patch.object(app,'intel_bob_capability',return_value={'available':False}), \
                         patch.object(app,'arib_decoder_available',return_value=True), \
                         patch.object(app,'intel_dvb_overlay_available',return_value=False), \
                         patch.object(app,'tvh_json',return_value={'entries':[RAW],'total':1}), \
                         patch('recordings.TRACKS',{}), \
                         patch('recordings.inspect_source',return_value=info), \
                         patch('recordings.SourceBridge') as bridge, \
                         patch.object(app.subprocess,'Popen',side_effect=spawned) as popen, \
                         patch.object(app.threading,'Thread'):
                        bridge.return_value.url='http://127.0.0.1:9999/rec.ts'
                        res=recordings.start(app,handler,{'recording':RECORDING,'offset':5,'mode':'cpu','subtitle':0})
                        item=app.SESSIONS[res['id']]
                        if want_inter:
                            self.assertEqual(popen.call_count,2)
                            inter_cmd=popen.call_args_list[0].args[0]
                            enc_cmd=popen.call_args_list[1].args[0]
                            self.assertEqual(inter_cmd[inter_cmd.index('-i')+1],'http://127.0.0.1:9999/rec.ts')
                            self.assertIn('-readrate',inter_cmd);self.assertIn('5.0',inter_cmd)
                            self.assertEqual(enc_cmd[enc_cmd.index('-i')+1],'pipe:0')
                            self.assertNotIn('-canvas_size:s:0',enc_cmd)
                            self.assertIn('aresample=48000:async=1:first_pts=0',enc_cmd[enc_cmd.index('-af')+1])
                            self.assertIsNone(item.feed_input)
                            self.assertEqual(item.output['subtitle_clock'],'interleaved')
                            item.feed()
                        else:
                            self.assertEqual(popen.call_count,1)
                            enc_cmd=popen.call_args_list[0].args[0]
                            self.assertEqual(enc_cmd[enc_cmd.index('-i')+1],'http://127.0.0.1:9999/rec.ts')
                            self.assertIsNone(item.interleaver)
                        item.stop()
