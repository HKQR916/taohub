import importlib.util
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import threading
import time
import os
import subprocess
import sys
import shutil
import unittest
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch, Mock
from types import SimpleNamespace
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from arib_fixture import make_arib_fixture

spec = importlib.util.spec_from_file_location('harbour', Path(__file__).resolve().parents[1] / 'server.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
CHANNEL = 'a' * 32


class HEVCMetadataTests(unittest.TestCase):
    @staticmethod
    def init(config):
        def box(kind, payload):
            return (len(payload)+8).to_bytes(4,'big')+kind+payload
        data=box(b'hvcC',config)
        data=box(b'hvc1',bytes(78)+data)
        data=box(b'stsd',bytes(4)+(1).to_bytes(4,'big')+data)
        for kind in [b'stbl',b'minf',b'mdia',b'trak',b'moov']:
            data=box(kind,data)
        return data

    def test_actual_hevc_constraints_and_profile_compatibility_replace_hardcoded_playlist(self):
        config=bytes.fromhex('01 01 60 00 00 00 90 00 00 00 00 00 78 f0 00 fc fd f8 f8 00 00 0f 04')
        with tempfile.TemporaryDirectory() as root:
            folder=Path(root);(folder/'init.mp4').write_bytes(self.init(config))
            self.assertEqual(app.hevc_codec_string(folder/'init.mp4'),'hvc1.1.6.L120.90')
            file=folder/'master.m3u8'
            file.write_text('#EXTM3U\n#EXT-X-STREAM-INF:CODECS="hvc1.1.4.L120.B01,mp4a.40.2"\nindex.m3u8\n')
            item=SimpleNamespace(folder=folder,output={'codec':'h265'})
            rewritten=app.playback_media(item,file)
            self.assertIn(b'hvc1.1.6.L120.90,mp4a.40.2',rewritten)
            self.assertNotIn(b'B01',rewritten)
            self.assertIn('B01',file.read_text()) # FFmpeg's on-disk playlist is left intact.
            item.output={'codec':'h264'}
            self.assertEqual(app.playback_media(item,file),file.read_bytes())

    def test_high_tier_profile_space_constraints_and_invalid_boxes(self):
        config=bytes.fromhex('01 62 20 00 00 00 b0 01 00 00 00 00 99 f0 00 fc fd f8 f8 00 00 0f 04')
        with tempfile.TemporaryDirectory() as root:
            file=Path(root)/'init.mp4';file.write_bytes(self.init(config))
            self.assertEqual(app.hevc_codec_string(file),'hvc1.A2.4.H153.B0.1')
            for invalid in [b'',b'\x00\x00\x00\x02hvcC'+config,
                            (len(config)+8).to_bytes(4,'big')+b'mdat'+config,
                            self.init(config)[:-1]]:
                file.write_bytes(invalid);self.assertIsNone(app.hevc_codec_string(file))
            self.assertIsNone(app.hevc_codec_string(Path(root)/'missing.mp4'))


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http = app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = 'http://127.0.0.1:' + str(cls.http.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        app.cleanup()

    def setUp(self):
        self.config = app.connection_snapshot()
        self.saved_revision = app.CONFIG_REVISION
        self.data = tempfile.TemporaryDirectory()
        self.data_patch = patch.object(app, 'DATA_DIR', Path(self.data.name))
        self.file_patch = patch.object(app, 'SETTINGS_FILE', Path(self.data.name)/'connection.json')
        self.visibility_patch = patch.object(app, 'VISIBILITY_FILE', Path(self.data.name)/'channel-visibility.json')
        self.access_patch = patch.object(app, 'ACCESS', app.Access(Path(self.data.name)))
        self.access_patch.start()
        self.data_patch.start()
        self.file_patch.start()
        self.visibility_patch.start()
        self.mock = patch.object(app, 'channels', return_value=[{'id':CHANNEL, 'name':'測試', 'number':81}])
        self.mock.start()
        self.tracks_patch = patch.object(app, 'track_info', return_value={
            'has_video':True, 'has_audio':True, 'audio_only':False, 'audio_tracks':3,
            'subtitles':[], 'width':1920, 'height':1080,
            'source_frame_rate':'25', 'scan_known':True, 'interlaced':True})
        self.tracks_patch.start()

    def tearDown(self):
        self.mock.stop()
        self.tracks_patch.stop()
        app.SESSIONS.clear()
        app.CONFIG.clear()
        app.CONFIG.update(self.config)
        app.CONFIG_REVISION = self.saved_revision
        app.CACHE.update(at=0,channels=[])
        app.TRACK_CACHE.clear()
        app.TAG_CACHE.update(at=0,items=[])
        self.file_patch.stop()
        self.visibility_patch.stop()
        self.data_patch.stop()
        self.access_patch.stop()
        self.data.cleanup()

    def request(self, path, body=None, origin=None):
        headers = {'Content-Type':'application/json'}
        if origin:
            headers['Origin'] = origin
        request = Request(self.base+path, None if body is None else json.dumps(body).encode(), headers)
        try:
            with urlopen(request) as result:
                return result.status, result.read()
        except HTTPError as error:
            return error.code, error.read()

    def test_foreign_websites_cannot_start_transcoding(self):
        with patch.object(app, 'Playback') as playback:
            code, _ = self.request('/api/play', {'channel':CHANNEL}, 'https://other.example')
            self.assertEqual(code, 403)
            playback.assert_not_called()

    def test_unknown_channel_and_arbitrary_url_rejected(self):
        with patch.object(app, 'Playback') as playback:
            for bad in ('b'*32, 'http://example.com', '../etc/passwd'):
                code, _ = self.request('/api/play', {'channel':bad})
                self.assertEqual(code, 400)
            playback.assert_not_called()

    def test_bad_audio_and_mode_do_not_spawn_process(self):
        with patch.object(app, 'Playback') as playback:
            for settings in ({'mode':'shell'}, {'audio':-1}, {'audio':8}, {'frame_rate':61},
                             {'subtitle':-1}, {'subtitle':True}, {'subtitle':'0;something'},
                             {'mode':'copy','subtitle':0}, {'codec':'h266'},
                             {'bitrate_kbps':499}, {'bitrate_kbps':40001}, {'bitrate_kbps':True},
                             {'compatibility':'unknown'}, {'compatibility':'ios','mode':'copy'},
                             {'compatibility':'oneseg','mode':'copy'}, {'compatibility':'hq','mode':'copy'},
                             {'compatibility':'sd_low','mode':'copy'}, {'compatibility':'sd_smooth','mode':'copy'}):
                code, _ = self.request('/api/play', {'channel':CHANNEL, **settings})
                self.assertEqual(code, 400)
            playback.assert_not_called()

    def test_auto_preserves_fractional_rates_and_progressive_sources(self):
        for rate,interlaced,expected in [('25/1',True,'50'),('30000/1001',True,'60000/1001'),
                ('30/1',True,'60'),('25/1',False,'25'),('30000/1001',False,'30000/1001'),
                ('60000/1001',False,'60000/1001')]:
            result=app.resolve_processing({'source_frame_rate':rate,'interlaced':interlaced,'scan_known':True},'auto')
            self.assertEqual(result['frame_rate'],expected)
            self.assertEqual(result['deinterlace'],'send_field' if interlaced else 'none')
        with self.assertRaises(ValueError):
            app.resolve_processing({'source_frame_rate':None},'auto')

    def test_frame_sample_detects_interlacing_when_header_is_unknown(self):
        result=app.describe_tracks({'streams':[{'codec_type':'video','avg_frame_rate':'30000/1001','field_order':'unknown'}],
            'frames':[{'media_type':'video','interlaced_frame':1}]})
        self.assertTrue(result['interlaced'])
        self.assertEqual(app.resolve_processing(result,'auto')['frame_rate'],'60000/1001')

    def test_all_channel_pages_and_tag_memberships_are_preserved(self):
        def pages(path,params=None,connection=None):
            self.assertEqual(path,'/api/channel/grid')
            if params['start']==0:
                return {'total':3,'entries':[{'uuid':'a'*32,'name':'One','number':1,'tags':['tag-a','tag-b']},
                    {'uuid':'b'*32,'name':'Two','number':2,'tags':[]}]}
            return {'total':3,'entries':[{'uuid':'c'*32,'name':'Three','number':3,'tags':['tag-b']}]}
        with patch.object(app,'tvh_json',side_effect=pages):
            result=app.fetch_channels({'url':'http://tv.example'})
        self.assertEqual(len(result),3)
        self.assertEqual(result[0]['tags'],['tag-a','tag-b'])
        self.assertEqual(result[1]['tags'],[])

    def test_epg_artwork_uses_scoped_cache_refs_and_ignores_external_urls(self):
        reference=app.artwork_reference('imagecache/38')
        self.assertRegex(reference,r'^/artwork/[a-f0-9]{16}/38$')
        self.assertEqual(app.artwork_reference('/imagecache/38.png'),reference)
        for value in ('https://external.example/p.jpg','file:///etc/passwd','/imagecache/../settings',
                      '//evil.example/imagecache/38','imagecache/38?password=secret','data:image/png,test'):
            self.assertIsNone(app.artwork_reference(value))
        item=app.event({'channelUuid':CHANNEL,'title':'Show','image':'imagecache/38',
                        'imageStill':'imagecache/40','start':1,'stop':2})
        self.assertTrue(item['artwork'].endswith('/40'))
        app.CONFIG['url']='http://new.example:9981'
        self.assertNotEqual(app.artwork_reference('imagecache/38'),reference)

    def test_artwork_proxy_only_reads_cached_raster_images_from_current_server(self):
        from email.message import Message
        response=Mock();response.headers=Message();response.headers['Content-Type']='image/png'
        response.read.return_value=b'png-data';response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
        reference=app.artwork_reference('imagecache/38')
        with patch.object(app,'upstream',return_value=response) as upstream:
            code,data=self.request(reference)
            self.assertEqual((code,data),(200,b'png-data'))
            self.assertEqual(upstream.call_args.args[0],'/imagecache/38')
            response.headers.replace_header('Content-Type','text/html')
            self.assertEqual(self.request(reference)[0],415)
            response.headers.replace_header('Content-Type','image/png')
            response.read.return_value=b'x'*(2*1024*1024+1)
            self.assertEqual(self.request(reference)[0],413)
            app.CONFIG['url']='http://different.example:9981'
            self.assertEqual(self.request(reference)[0],404)
            self.assertEqual(upstream.call_count,3)

    def test_api_auto_selects_hevc_bitrate_and_ntsc_rate(self):
        info={'subtitles':[],'source_frame_rate':'30000/1001','scan_known':True,'interlaced':True}
        with patch.object(app,'track_info',return_value=info),patch.object(app,'Playback') as playback:
            playback.return_value.id=CHANNEL
            code,_=self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','frame_rate':'auto','codec':'h265','bitrate_kbps':4000})
            self.assertEqual(code,200)
            self.assertEqual(playback.call_args.args[3],'60000/1001')
            self.assertEqual(playback.call_args.args[6:8],('h265',4000))

    def test_fragmented_hls_init_and_media_files_are_served(self):
        with tempfile.TemporaryDirectory() as folder:
            item=Mock(folder=Path(folder),last_seen=0)
            app.SESSIONS[CHANNEL]=item
            for filename in ('init.mp4','seg00000001.m4s'):
                (item.folder/filename).write_bytes(b'fragment')
                code,data=self.request('/hls/'+CHANNEL+'/'+filename)
                self.assertEqual((code,data),(200,b'fragment'))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg integration tools not installed')
    def test_audio_clock_gap_is_filled_with_real_samples_for_native_hls(self):
        # Native HLS consumes AAC samples directly, so a PTS gap needs actual
        # silence/resampling; changing timestamps alone is not sufficient.
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);source=root/'gap.ts'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',
                'testsrc2=size=320x180:rate=50:duration=8','-f','lavfi','-i',
                'sine=frequency=800:sample_rate=48000:duration=8',
                '-af',r'asetpts=PTS+0.35/TB*gte(T\,2)',
                '-c:v','libx264','-preset','ultrafast','-bf','0','-c:a','aac',
                '-f','mpegts',str(source)],check=True,timeout=20,stderr=subprocess.PIPE)
            results={}
            for fixed in (False,True):
                folder=root/str(fixed);folder.mkdir()
                args=app.command(folder,'cpu',frame_rate=50,bitrate_kbps=500,
                    processing={'deinterlace':'none'})
                args[args.index('pipe:0')]=str(source)
                args[args.index('-preset')+1]='ultrafast'
                if not fixed:
                    i=args.index('-af');del args[i:i+2]
                subprocess.run(args,check=True,timeout=25,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                packets=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','a',
                    '-show_packets','-show_entries','packet=pts_time','-of','json',str(folder/'index.m3u8')],timeout=10))['packets']
                pts=[float(p['pts_time']) for p in packets]
                results[fixed]=(max(b-a-1024/48000 for a,b in zip(pts,pts[1:])),len(pts))
            self.assertGreater(results[False][0],0.3)
            self.assertLess(abs(results[True][0]),0.00001)
            self.assertGreater(results[True][1],results[False][1]+10)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg integration tools not installed')
    def test_ntsc_and_60i_outputs_keep_field_rate_and_hevc_uses_hvc1(self):
        cases=[('60000/1001','h264'),('60','h264'),('50','h265')]
        for field_rate,codec in cases:
            with self.subTest(field_rate=field_rate,codec=codec),tempfile.TemporaryDirectory() as folder:
                folder=Path(folder)
                source=folder/'source.ts'
                subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',
                    f'testsrc2=size=320x180:rate={field_rate}:duration=2','-vf','tinterlace=interleave_top',
                    '-c:v','mpeg2video','-flags','+ildct+ilme','-top','1','-f','mpegts',str(source)],check=True,timeout=15)
                probed=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(source)]))
                info=app.describe_tracks(probed)
                info['scan_known']=True
                processing=app.resolve_processing(info,'auto')
                self.assertEqual(processing['frame_rate'],field_rate)
                cmd=app.command(folder,'cpu',0,processing['frame_rate'],codec=codec,bitrate_kbps=500,processing=processing)
                cmd[cmd.index('pipe:0')]=str(source)
                subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=30)
                result=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                    '-show_entries','stream=avg_frame_rate,codec_name,codec_tag_string','-of','json',str(folder/'index.m3u8')]))['streams'][0]
                self.assertEqual(app.Fraction(result['avg_frame_rate']),app.Fraction(field_rate))
                self.assertEqual(result['codec_name'],'hevc' if codec=='h265' else 'h264')
                if codec=='h265':
                    self.assertEqual(result['codec_tag_string'],'hvc1')
                    self.assertTrue((folder/'init.mp4').exists())
                    self.assertTrue(list(folder.glob('*.m4s')))

    def test_dvb_track_ordinals_include_other_subtitle_types(self):
        result=app.describe_tracks({'streams':[
            {'codec_type':'video','width':1920,'height':1080},
            {'codec_type':'subtitle','codec_name':'teletext'},
            {'codec_type':'subtitle','codec_name':'dvb_subtitle','tags':{'language':'CHI'}},
            {'codec_type':'subtitle','codec_name':'dvb_subtitle','tags':{'language':'ENG'}}]})
        self.assertEqual([x['index'] for x in result['subtitles']],[1,2])
        self.assertIn('Chinese',result['subtitles'][0]['label'])
        self.assertEqual((result['width'],result['height']),(1920,1080))

    def test_only_detected_dvb_tracks_can_be_selected(self):
        tracks={'subtitles':[{'index':1,'label':'English'}],'width':1920,'height':1080}
        with patch.object(app,'track_info',return_value=tracks),patch.object(app,'Playback') as playback:
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','subtitle':0})[0],400)
            playback.assert_not_called()
            playback.return_value.id=CHANNEL
            code,_=self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','subtitle':1,'frame_rate':50})
            self.assertEqual(code,200)
            self.assertEqual(playback.call_args.args,(CHANNEL,'cpu',0,'50',1,(1920,1080),'h264',8000,{'frame_rate':'50','deinterlace':'send_field','source_frame_rate':None,'interlaced':None},None,'dvb_subtitle','standard'))

    def test_arib_discovery_preserves_subtitle_ordinals_and_format(self):
        info=app.describe_tracks({'streams':[
            {'codec_type':'video','width':1440,'height':1080},
            {'codec_type':'subtitle','codec_name':'dvb_teletext'},
            {'codec_type':'subtitle','codec_name':'arib_caption','index':4},
            {'codec_type':'subtitle','codec_name':'dvb_subtitle','index':5,'tags':{'language':'eng'}}]})
        self.assertEqual([t['index'] for t in info['subtitles']],[1,2])
        self.assertEqual(info['subtitles'][0]['codec'],'arib_caption')
        self.assertEqual(info['subtitles'][0]['label'],'Japanese · ARIB track 2')
        self.assertIsNone(info['subtitles'][0]['canvas'])
        self.assertIsNone(info['subtitles'][1]['canvas'])

    def test_arib_requires_bitmap_renderer_but_off_still_plays(self):
        info={'subtitles':[{'index':1,'codec':'arib_caption','label':'Japanese'}],
              'width':1440,'height':1080,'source_frame_rate':'30000/1001','scan_known':True,'interlaced':True}
        with patch.object(app,'track_info',return_value=info),patch.object(app,'Playback') as playback,\
                patch.object(app,'arib_decoder_available',return_value=False):
            code,data=self.request('/api/tracks?channel='+CHANNEL)
            self.assertEqual(code,200)
            track=json.loads(data)['subtitles'][0]
            self.assertFalse(track['supported'])
            self.assertIn('libaribcaption',track['unavailable_reason'])
            code,data=self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','subtitle':1})
            self.assertEqual(code,503)
            self.assertIn(b'libaribcaption',data)
            playback.assert_not_called()
            playback.return_value.id=CHANNEL
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu'})[0],200)
        with patch.object(app,'track_info',return_value=info),patch.object(app,'Playback') as playback,\
                patch.object(app,'arib_decoder_available',return_value=True):
            playback.return_value.id=CHANNEL
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','subtitle':1})[0],200)
            self.assertEqual(playback.call_args.args[-3:-1],((1440,1080),'arib_caption'))

    def test_ios_api_preserves_field_rate_and_subtitles_with_compatible_codec(self):
        info={'subtitles':[{'index':0,'codec':'dvb_subtitle','canvas':[720,576]}],
              'width':1920,'height':1080,'source_frame_rate':'30000/1001','scan_known':True,'interlaced':True}
        with patch.object(app,'track_info',return_value=info),patch.object(app,'Playback') as playback:
            playback.return_value.id=CHANNEL
            code,_=self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','compatibility':'ios',
                'codec':'h265','bitrate_kbps':20000,'subtitle':0})
            self.assertEqual(code,200)
            args=playback.call_args.args
            self.assertEqual(args[3],'60000/1001')
            self.assertEqual(args[4],0)
            self.assertEqual(args[6:8],('h264',4000))
            self.assertEqual(args[8]['deinterlace'],'send_field')
            self.assertEqual(args[-1],'ios')

    def test_native_hls_waits_for_three_complete_segments_and_init(self):
        with tempfile.TemporaryDirectory() as folder:
            item=app.Playback.__new__(app.Playback)
            item.folder=Path(folder);item.proc=Mock();item.proc.poll.return_value=None
            item.id=CHANNEL;item.error=None;item.created=time.monotonic();item.output={}
            entries=['#EXTM3U','#EXT-X-MAP:URI="init.mp4"']
            for i in range(3):
                name=f'seg{i:08d}.m4s';(item.folder/name).write_bytes(b'segment')
                entries+=['#EXTINF:2.0,',name]
                (item.folder/'index.m3u8').write_text('\n'.join(entries)+'\n')
                self.assertFalse(item.status()['ready'])
            (item.folder/'init.mp4').write_bytes(b'init')
            self.assertTrue(item.status()['ready'])
            (item.folder/'master.m3u8').write_text('#EXTM3U\n')
            self.assertTrue(item.status()['url'].endswith('/master.m3u8'))
            (item.folder/'seg00000002.m4s').unlink()
            self.assertFalse(item.status()['ready'])

    def test_native_hls_range_and_head_requests(self):
        with tempfile.TemporaryDirectory() as folder:
            item=Mock(folder=Path(folder),last_seen=0);app.SESSIONS[CHANNEL]=item
            (item.folder/'init.mp4').write_bytes(b'0123456789')
            url=self.base+'/hls/'+CHANNEL+'/init.mp4'
            for value,wanted,content_range in [('bytes=0-1',b'01','bytes 0-1/10'),
                    ('bytes=8-',b'89','bytes 8-9/10'),('bytes=-3',b'789','bytes 7-9/10')]:
                with urlopen(Request(url,headers={'Range':value})) as r:
                    self.assertEqual(r.status,206)
                    self.assertEqual(r.read(),wanted)
                    self.assertEqual(r.headers['Content-Range'],content_range)
                    self.assertEqual(r.headers['Accept-Ranges'],'bytes')
            with urlopen(Request(url,method='HEAD')) as r:
                self.assertEqual(r.status,200);self.assertEqual(r.read(),b'')
                self.assertEqual(r.headers['Content-Length'],'10')
            for value in ('bytes=10-','bytes=-0','bytes=0-1,3-4'):
                with self.assertRaises(HTTPError) as caught:urlopen(Request(url,headers={'Range':value}))
                self.assertEqual(caught.exception.code,416)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg integration tools not installed')
    def test_ios_anamorphic_source_outputs_real_50_5994_60p_main32_fmp4(self):
        for rate in ('50','60000/1001','60'):
          with self.subTest(rate=rate), tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);source=folder/'source.ts'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',
                f'testsrc2=size=1440x1080:rate={rate}:duration=2',
                '-vf','setsar=4/3,tinterlace=interleave_top','-c:v','mpeg2video',
                '-flags','+ildct+ilme','-top','1','-f','mpegts',str(source)],check=True,timeout=20)
            args=app.command(folder,'cpu',frame_rate=rate,bitrate_kbps=3000,
                processing={'deinterlace':'send_field'},compatibility='ios')
            args[args.index('pipe:0')]=str(source)
            subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=25)
            data=json.loads(subprocess.check_output(['ffprobe','-v','quiet','-select_streams','v',
                '-show_entries','stream=codec_name,profile,level,width,height,sample_aspect_ratio,avg_frame_rate',
                '-of','json',str(folder/'index.m3u8')]))['streams'][0]
            self.assertEqual((data['width'],data['height']),(1280,720))
            self.assertEqual((data['codec_name'],data['profile'],data['level']),('h264','Main',32))
            self.assertEqual(data['sample_aspect_ratio'],'1:1')
            self.assertEqual(data['avg_frame_rate'],rate+'/1' if '/' not in rate else rate)
            master=(folder/'master.m3u8').read_text()
            self.assertIn('CODECS="avc1.4d4020"',master)
            self.assertTrue((folder/'init.mp4').exists())
            self.assertIn('#EXT-X-MAP:URI="init.mp4"',(folder/'index.m3u8').read_text())
            hashes=subprocess.check_output(['ffmpeg','-v','error','-i',str(folder/'index.m3u8'),
                '-map','0:v:0','-f','framemd5','-']).decode()
            frames=[line.rsplit(',',1)[-1].strip() for line in hashes.splitlines() if not line.startswith('#')]
            self.assertGreaterEqual(len(frames),96)
            self.assertGreater(len(set(frames))/len(frames),0.95)

    def test_ios_vaapi_keeps_50_5994_60fps_and_progressive_native_rate(self):
        for source,interlaced,target in [('25',True,'50'),('30000/1001',True,'60000/1001'),
                                        ('30',True,'60'),('25',False,'25')]:
            info={'source_frame_rate':source,'scan_known':True,'interlaced':interlaced,'subtitles':[]}
            with tempfile.TemporaryDirectory() as device_dir, patch.object(app,'track_info',return_value=info),patch.object(app,'Playback') as playback,\
                    patch.object(app,'VAAPI_DEVICE',str(Path(device_dir)/'renderD128')),\
                    patch.object(app,'intel_bob_capability',return_value={'available':True,'reason':'fixture'}):
                Path(app.VAAPI_DEVICE).touch()
                playback.return_value.id=CHANNEL
                self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'vaapi','compatibility':'ios'})[0],200)
                self.assertEqual(playback.call_args.args[3],target)
            args=app.command(Path('/tmp'),'vaapi',frame_rate=target,compatibility='ios')
            self.assertEqual(args[args.index('-level:v')+1],'3.2' if interlaced else '3.1')
            self.assertEqual(args[args.index('-r')+1],target)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg integration tools not installed')
    def test_43_picture_is_stretched_to_169_in_standard_and_ios_hls(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);source=root/'source.ts'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                'testsrc2=size=720x576:rate=50:duration=2','-vf','setsar=16/15,tinterlace=interleave_top',
                '-c:v','mpeg2video','-flags','+ildct+ilme','-top','1','-f','mpegts',str(source)],check=True,timeout=20)
            for compatibility in ('standard','ios'):
                with self.subTest(compatibility=compatibility):
                    folder=root/compatibility;folder.mkdir()
                    args=app.command(folder,'cpu',frame_rate=50,bitrate_kbps=1000,
                        processing={'deinterlace':'send_field'},compatibility=compatibility)
                    args[args.index('pipe:0')]=str(source)
                    subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=25)
                    stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                        '-show_entries','stream=width,height,sample_aspect_ratio,display_aspect_ratio,avg_frame_rate',
                        '-of','json',str(folder/'index.m3u8')]))['streams'][0]
                    self.assertEqual((stream['width'],stream['height']),(1024,576))
                    self.assertEqual(stream['display_aspect_ratio'],'16:9')
                    self.assertEqual(stream['sample_aspect_ratio'],'1:1')
                    self.assertEqual(stream['avg_frame_rate'],'50/1')

    def test_stretch_is_applied_after_subtitle_overlay_before_cpu_or_vaapi_encode(self):
        for mode in ('cpu','vaapi'):
            for codec in ('h264','h265'):
                for compatibility in ('standard','ios'):
                    args=app.command(Path('/tmp'),mode,subtitle=0,canvas=(720,576),codec=codec,
                        compatibility=compatibility)
                    graph=args[args.index('-filter_complex')+1]
                    self.assertLess(graph.index('overlay='),graph.index('setdar=16/9'))
                    self.assertLess(graph.index('setdar=16/9'),graph.index('format='))

    @unittest.skipUnless(app.arib_decoder_available(app.FFMPEG),'Set FFMPEG/FFPROBE to the patched ARIB build')
    def test_arib_explicit_clear_and_finite_expiry_without_premature_time_only_clear(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);source=root/'source.ts'
            # The production media build omits libavdevice/lavfi inputs.
            make_arib_fixture(source,os.getenv('FIXTURE_FFMPEG',shutil.which('ffmpeg') or app.FFMPEG))
            frames=json.loads(subprocess.check_output([app.FFPROBE,'-v','error','-sub_type','bitmap',
                '-canvas_size','640x360','-select_streams','s','-show_frames','-of','json',str(source)],timeout=20))['frames']
            self.assertEqual([f['pts_time'] for f in frames if not f['num_rects']],['1.500000','6.000000'])
            self.assertNotIn('1.000000',[f['pts_time'] for f in frames])
            timed=next(f for f in frames if f['pts_time']=='3.000000')
            self.assertEqual(timed['end_display_time'],1000)
            for compatibility in ('standard','ios'):
                folder=root/compatibility;folder.mkdir()
                args=app.command(folder,'cpu',frame_rate=25,subtitle=0,canvas=(640,360),
                    bitrate_kbps=1000,processing={'deinterlace':'none'},subtitle_codec='arib_caption',
                    compatibility=compatibility)
                args[args.index('pipe:0')]=str(source)
                subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=25)
                pixels=subprocess.check_output([app.FFMPEG,'-v','error','-i',str(folder/'index.m3u8'),
                    '-vf','fps=4,scale=160:90,format=gray','-an','-f','rawvideo','-'],timeout=20)
                for seconds,visible in [(.25,False),(.75,True),(1.25,True),(2,False),
                                        (3.25,True),(4.5,False),(5.25,True),(6.25,False)]:
                    frame=pixels[int(seconds*4)*14400:(int(seconds*4)+1)*14400]
                    self.assertEqual(max(frame)>40,visible,(compatibility,seconds))

    def test_sd_1mbps_hq_modes_options_commands_limits_and_media(self):
        from access import Access, DEFAULT_LIMITS
        with tempfile.TemporaryDirectory() as td:
            acc=Access(td);acc.config['enabled']=False
            with patch.object(app,'ACCESS',acc),patch.object(app,'intel_bob_capability',return_value={'available':False}):
                # PAL, NTSC, and progressive frame-rate mapping
                for src_rate, interlaced, low_want, low_deint, smooth_want, smooth_deint in [
                    ('25/1', True, '25', 'send_frame', '50', 'send_field'),
                    ('30000/1001', True, '30000/1001', 'send_frame', '60000/1001', 'send_field'),
                    ('50/1', False, '25', 'none', '50', 'none'),
                    ('60000/1001', False, '30000/1001', 'none', '60000/1001', 'none'),
                ]:
                    info={'subtitles':[],'width':1920,'height':1080,'source_frame_rate':src_rate,'scan_known':True,'interlaced':interlaced}
                    low=app.playback_options({'mode':'cpu','compatibility':'sd_low','codec':'h264','bitrate_kbps':8000,'frame_rate':'50'},info,{'limits':DEFAULT_LIMITS},{})
                    self.assertEqual((low['frame_rate'],low['processing']['deinterlace'],low['bitrate_kbps'],low['max_height'],low['codec']),(low_want,low_deint,1000,480,'h264'))
                    sm=app.playback_options({'mode':'cpu','compatibility':'sd_smooth','codec':'h265','bitrate_kbps':8000,'frame_rate':'25'},info,{'limits':DEFAULT_LIMITS},{})
                    self.assertEqual((sm['frame_rate'],sm['processing']['deinterlace'],sm['bitrate_kbps'],sm['max_height'],sm['codec']),(smooth_want,smooth_deint,1000,480,'h265'))
                # Account limits clamp bitrate, height, fps, and allow h265-only accounts
                acc.config['enabled']=True
                info={'subtitles':[],'width':1920,'height':1080,'source_frame_rate':'25/1','scan_known':True,'interlaced':True}
                capped=app.playback_options({'mode':'cpu','compatibility':'sd_smooth','codec':'h265','bitrate_kbps':8000},
                    info,{'limits':{**DEFAULT_LIMITS,'max_bitrate_kbps':600,'max_height':360,'max_fps':25,'codecs':['h265']}},{})
                self.assertEqual((capped['codec'],capped['bitrate_kbps'],capped['max_height'],capped['frame_rate']),('h265',600,360,'25'))

        # Verify VAAPI flags (HQ scale, B-frames, quality=1 for h264 auto, translation -bf 0 override)
        va=app.command(Path('/tmp'),'vaapi',deinterlacer='vaapi_bob',frame_rate='50',bitrate_kbps=1000,max_height=480,
                       processing={'deinterlace':'send_field'},compatibility='sd_smooth',codec='h264')
        self.assertIn(':mode=hq:format=nv12',va[va.index('-vf')+1])
        self.assertEqual(va[va.index('-bf')+1],'2')
        self.assertEqual(va[va.index('-quality')+1],'1')
        self.assertEqual(va[va.index('-bufsize')+1],'3000k')
        self.assertEqual(va[va.index('-b:a')+1],'96k')
        # hevc_vaapi auto omits -quality; explicit vaapi_quality is honored
        va_hevc=app.command(Path('/tmp'),'vaapi',deinterlacer='vaapi_bob',frame_rate='50',bitrate_kbps=1000,max_height=480,
                            processing={'deinterlace':'send_field'},compatibility='sd_smooth',codec='h265')
        self.assertNotIn('-quality',va_hevc)
        va_exp=app.command(Path('/tmp'),'vaapi',deinterlacer='vaapi_bob',frame_rate='50',bitrate_kbps=1000,max_height=480,
                           processing={'deinterlace':'send_field'},compatibility='sd_smooth',codec='h265',vaapi_quality=3)
        self.assertEqual(va_exp[va_exp.index('-quality')+1],'3')
        # Bilingual translation keeps -bf 0 override
        va_tr=app.command(Path('/tmp'),'vaapi',deinterlacer='vaapi_bob',frame_rate='50',bitrate_kbps=1000,max_height=480,
                          processing={'deinterlace':'send_field'},compatibility='sd_smooth',codec='h264',translation=(1,{}))
        self.assertEqual(va_tr[len(va_tr)-1 - va_tr[::-1].index('-bf') + 1],'0')

        # Verify CPU flags (lanczos, fast/veryfast auto, aq-mode=2, explicit cpu_preset honored)
        cp=app.command(Path('/tmp'),'cpu',frame_rate='25',bitrate_kbps=1000,max_height=480,
                       processing={'deinterlace':'send_frame'},compatibility='sd_low',codec='h264')
        self.assertIn(':flags=lanczos',cp[cp.index('-vf')+1])
        self.assertEqual(cp[cp.index('-preset')+1],'fast')
        self.assertEqual(cp[cp.index('-aq-mode')+1],'2')
        self.assertEqual(cp[cp.index('-bufsize')+1],'3000k')
        self.assertEqual(cp[cp.index('-b:a')+1],'96k')
        cp_hevc=app.command(Path('/tmp'),'cpu',frame_rate='25',bitrate_kbps=1000,max_height=480,
                            processing={'deinterlace':'send_frame'},compatibility='sd_low',codec='h265')
        self.assertEqual(cp_hevc[cp_hevc.index('-preset')+1],'veryfast')
        self.assertIn(':aq-mode=2',cp_hevc[cp_hevc.index('-x265-params')+1])
        cp_exp=app.command(Path('/tmp'),'cpu',frame_rate='25',bitrate_kbps=1000,max_height=480,
                           processing={'deinterlace':'send_frame'},compatibility='sd_low',codec='h264',cpu_preset='medium')
        self.assertEqual(cp_exp[cp_exp.index('-preset')+1],'medium')

        if shutil.which('ffmpeg') and shutil.which('ffprobe'):
            with tempfile.TemporaryDirectory() as td:
                folder=Path(td);source=folder/'src25i.ts'
                subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=720x576:rate=50:duration=2',
                    '-f','lavfi','-i','sine=frequency=440:duration=2','-vf','tinterlace=interleave_top',
                    '-c:v','mpeg2video','-flags','+ildct+ilme','-top','1','-c:a','ac3','-f','mpegts',str(source)],check=True,timeout=20)
                for compat, want_fps, deint in [('sd_low','25/1','send_frame'),('sd_smooth','50/1','send_field')]:
                    out=folder/compat;out.mkdir()
                    args=app.command(out,'cpu',frame_rate=want_fps.split('/')[0],bitrate_kbps=1000,max_height=480,
                                     processing={'deinterlace':deint},compatibility=compat,codec='h264')
                    args[args.index('pipe:0')]=str(source)
                    subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=25)
                    self.assertTrue((out/'init.mp4').exists())
                    self.assertTrue((out/'master.m3u8').exists())
                    streams=json.loads(subprocess.check_output(['ffprobe','-v','quiet','-show_streams','-of','json',str(out/'index.m3u8')]))['streams']
                    v=next(s for s in streams if s['codec_type']=='video');a=next(s for s in streams if s['codec_type']=='audio')
                    self.assertEqual((v['codec_name'],v['profile'],v['width'],v['height'],v['avg_frame_rate']),('h264','High',854,480,want_fps))
                    self.assertEqual((a['codec_name'],a['sample_rate']),('aac','48000'))

    def test_oneseg_and_hq_modes_api_commands_and_limits(self):
        info={'subtitles':[{'index':0,'codec':'dvb_subtitle','canvas':None}],
              'width':1920,'height':1080,'source_frame_rate':'25/1','scan_known':True,'interlaced':True}
        with patch.object(app,'track_info',return_value=info),patch.object(app,'Playback') as playback:
            playback.return_value.id=CHANNEL
            code,_=self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','compatibility':'oneseg',
                'codec':'h265','bitrate_kbps':12000,'max_height':1080,'subtitle':0})
            self.assertEqual(code,200)
            args=playback.call_args.args
            self.assertEqual(args[3],'15')
            self.assertEqual(args[6:8],('h264',350))
            self.assertEqual(args[8],{'deinterlace':'send_frame','frame_rate':'15'})
            self.assertEqual(args[9],None)
            self.assertEqual(args[11],'oneseg')
            self.assertEqual(playback.call_args.kwargs['max_height'],180)
            code,_=self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','compatibility':'hq',
                'codec':'h265','bitrate_kbps':8000,'subtitle':0})
            self.assertEqual(code,200)
            args=playback.call_args.args
            self.assertEqual(args[3],'50')
            self.assertEqual(args[6:8],('h264',16000))
            self.assertEqual(args[11],'hq')
        one=app.command(Path('/tmp'),'cpu',frame_rate='15',bitrate_kbps=350,max_height=180,
                        processing={'deinterlace':'send_frame'},compatibility='oneseg')
        self.assertEqual(one[one.index('-profile:v')+1],'main')
        self.assertEqual(one[one.index('-level:v')+1],'3.1')
        self.assertEqual(one[one.index('-b:a')+1],'64k')
        self.assertEqual(one[one.index('-r')+1],'15')
        self.assertIn('min(ih,180)',one[one.index('-vf')+1])
        hq=app.command(Path('/tmp'),'cpu',frame_rate='50',bitrate_kbps=16000,
                       processing={'deinterlace':'send_field'},compatibility='hq')
        self.assertEqual(hq[hq.index('-b:v')+1],'16000k')
        self.assertEqual(hq[hq.index('-b:a')+1],'256k')
        self.assertIn('flags=lanczos',hq[hq.index('-vf')+1])

        # Account limits must still cap HQ and reject modes requiring H.264 when disallowed.
        from access import Access, DEFAULT_LIMITS
        with tempfile.TemporaryDirectory() as td:
            acc=Access(td);acc.config['enabled']=True
            with patch.object(app,'ACCESS',acc),patch.object(app,'intel_bob_capability',return_value={'available':False}):
                opts=app.playback_options({'mode':'cpu','compatibility':'hq','bitrate_kbps':8000},
                    info,{'limits':{**DEFAULT_LIMITS,'max_bitrate_kbps':6000,'max_height':720,'codecs':['h264']}},{})
                self.assertEqual((opts['codec'],opts['bitrate_kbps'],opts['max_height']),('h264',6000,720))
                for compat in ('hq','oneseg','ios'):
                    with self.assertRaises(app.ChannelAccessDenied):
                        app.playback_options({'mode':'cpu','compatibility':compat},
                            info,{'limits':{**DEFAULT_LIMITS,'codecs':['h265']}},{})

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg integration tools not installed')
    def test_oneseg_and_hq_produce_expected_media(self):
        with tempfile.TemporaryDirectory() as td:
            folder=Path(td);source=folder/'src.ts'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=25:duration=2',
                '-f','lavfi','-i','sine=frequency=440:duration=2','-c:v','libx264','-preset','ultrafast',
                '-c:a','ac3','-f','mpegts',str(source)],check=True,timeout=20)
            one_dir=folder/'oneseg';one_dir.mkdir()
            one_args=app.command(one_dir,'cpu',frame_rate='15',bitrate_kbps=350,max_height=180,
                processing={'deinterlace':'none'},compatibility='oneseg')
            one_args[one_args.index('pipe:0')]=str(source)
            subprocess.run(one_args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=25)
            probe=json.loads(subprocess.check_output(['ffprobe','-v','quiet','-show_streams','-of','json',str(one_dir/'index.m3u8')]))['streams']
            v=next(s for s in probe if s['codec_type']=='video');a=next(s for s in probe if s['codec_type']=='audio')
            self.assertEqual((v['codec_name'],v['profile'],v['level'],v['width'],v['height'],v['avg_frame_rate']),('h264','Main',31,320,180,'15/1'))
            self.assertEqual((a['codec_name'],a['sample_rate']),('aac','48000'))
            hq_dir=folder/'hq';hq_dir.mkdir()
            hq_args=app.command(hq_dir,'cpu',frame_rate='25',bitrate_kbps=16000,
                processing={'deinterlace':'none'},compatibility='hq')
            hq_args[hq_args.index('pipe:0')]=str(source)
            subprocess.run(hq_args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=25)
            probe_hq=json.loads(subprocess.check_output(['ffprobe','-v','quiet','-show_streams','-of','json',str(hq_dir/'index.m3u8')]))['streams']
            vh=next(s for s in probe_hq if s['codec_type']=='video')
            self.assertEqual((vh['codec_name'],vh['profile']),('h264','High'))

    def test_arib_renderer_is_scoped_and_uses_video_canvas_for_all_encoders(self):
        for mode in ('cpu','vaapi'):
            for codec in ('h264','h265'):
                args=app.command(Path('/tmp'),mode,subtitle=2,canvas=(1440,1080),codec=codec,subtitle_codec='arib_caption')
                self.assertEqual(args[args.index('-c:s:2')+1],'libaribcaption')
                self.assertEqual(args[args.index('-sub_type:s:2')+1],'bitmap')
                self.assertEqual(args[args.index('-canvas_size:s:2')+1],'1440x1080')
                self.assertIn('[0:s:2]scale=1440:1080',args[args.index('-filter_complex')+1])
                self.assertNotIn('-sub_type:s:0',args)
        dvb=app.command(Path('/tmp'),'cpu',subtitle=0,canvas=(1920,1080))
        self.assertNotIn('libaribcaption',dvb)
        self.assertNotIn('-canvas_size:s:0',dvb)
        self.assertEqual(dvb[dvb.index('-thread_queue_size')+1],'512')
        dvb_explicit=app.command(Path('/tmp'),'cpu',subtitle=0,canvas=(1920,1080),subtitle_canvas=(720,576))
        self.assertEqual(dvb_explicit[dvb_explicit.index('-canvas_size:s:0')+1],'720x576')

    def test_arib_capability_distinguishes_ass_only_decoder(self):
        app.arib_decoder_available.cache_clear()
        for output,expected in [(' S..... libaribb24 ARIB caption (codec arib_caption)\n',False),
                                (' S..... libaribcaption ARIB caption (codec arib_caption)\n',True)]:
            with patch.object(app.subprocess,'run',return_value=Mock(returncode=0,stdout=output)):
                self.assertEqual(app.arib_decoder_available('test-'+str(expected)),expected)
        app.arib_decoder_available.cache_clear()

    def test_track_cache_is_discarded_when_connection_changes(self):
        self.tracks_patch.stop()
        tracks={'subtitles':[],'width':1920,'height':1080}
        with patch.object(app,'probe_tracks',return_value=tracks) as probe:
            self.assertEqual(app.track_info(CHANNEL),tracks)
            self.assertEqual(app.track_info(CHANNEL),tracks)
            probe.assert_called_once()
            app.save_settings({'url':'http://different.example','username':'','password':''})
            self.assertEqual(app.track_info(CHANNEL),tracks)
            self.assertEqual(probe.call_count,2)

    def test_radio_detection_and_api_bypass_video_gpu_and_auto_rate(self):
        info=app.describe_tracks({'streams':[{'codec_type':'audio','codec_name':'mp2'}]})
        self.assertTrue(info['audio_only'])
        self.assertFalse(info['has_video'])
        with patch.object(app,'track_info',return_value=info),patch.object(app,'Playback') as playback:
            playback.return_value.id=CHANNEL
            for mode in ('vaapi','cpu','copy'):
                code,data=self.request('/api/play',{'channel':CHANNEL,'mode':mode,'codec':'h265','frame_rate':'auto'})
                self.assertEqual(code,200,data)
                self.assertEqual(playback.call_args.args[1],'audio')
                self.assertIsNone(playback.call_args.args[8])
                app.SESSIONS.clear()
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'audio':1})[0],400)

    def test_dvb_native_canvas_and_display_window_are_not_video_dimensions(self):
        # Full display 1280x720, with a smaller window: retain the full display.
        payload=bytes.fromhex('0f140001000d0804ff02cf006400c7019001f3')
        hexdump='\n00000000: '+payload.hex(' ')+'  test\n'
        self.assertEqual(app.subtitle_canvases({'packets':[{'stream_index':5,'data':hexdump}]}),{5:(1280,720)})
        self.assertEqual(app.subtitle_canvases({'packets':[{'stream_index':5,'data':'00000000: 0f1000010000  ....'}]}),{})
        # ETSI EN 300 743 0x20 0x00 prefix and PCS-only HD/SD coordinate inference.
        dds_prefixed=bytes.fromhex('20000f140001000500077f0437')
        self.assertEqual(app.subtitle_canvases({'packets':[{'stream_index':3,'data':'00000000: '+dds_prefixed.hex(' ')+'  dds'}]}),{3:(1920,1080)})
        pcs_hd=bytes.fromhex('0f10000100080774000003840320')  # region x=900, y=800 -> HD
        self.assertEqual(app.subtitle_canvases({'packets':[{'stream_index':4,'data':'00000000: '+pcs_hd.hex(' ')+'  pcs'}]}),{4:(1920,1080)})
        pcs_sd=bytes.fromhex('0f100001000807740000012401fe')  # region x=292, y=510 -> SD
        self.assertEqual(app.subtitle_canvases({'packets':[{'stream_index':6,'data':'00000000: '+pcs_sd.hex(' ')+'  pcs'}]}),{6:(720,576)})
        args=app.command(Path('/tmp'),'cpu',subtitle=0,canvas=(1920,1080),subtitle_canvas=(720,576))
        self.assertEqual(args[args.index('-canvas_size:s:0')+1],'720x576')
        graph=args[args.index('-filter_complex')+1]
        self.assertIn('scale=1920:1080',graph)
        # An HD subtitle canvas remains HD and is not incorrectly forced to SD.
        args=app.command(Path('/tmp'),'cpu',subtitle=0,canvas=(1920,1080),subtitle_canvas=(1920,1080))
        self.assertEqual(args[args.index('-canvas_size:s:0')+1],'1920x1080')

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg integration tools not installed')
    def test_audio_only_source_produces_aac_hls_without_video(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            source=folder/'radio.ts'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','sine=frequency=440:duration=5',
                '-c:a','mp2','-f','mpegts',str(source)],check=True,timeout=15)
            args=app.command(folder,'audio',codec='h265')
            self.assertNotIn('-vaapi_device',args)
            self.assertNotIn('-c:v',args)
            self.assertNotIn('-r',args)
            args[args.index('pipe:0')]=str(source)
            subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=20)
            streams=json.loads(subprocess.check_output(['ffprobe','-v','quiet','-show_entries',
                'stream=codec_type,codec_name','-of','json',str(folder/'index.m3u8')]))['streams']
            self.assertEqual([(s['codec_type'],s['codec_name']) for s in streams],[('audio','aac')])
            pcm=subprocess.check_output(['ffmpeg','-v','error','-i',str(folder/'index.m3u8'),
                '-t','1','-f','s16le','-ac','1','-'],timeout=15)
            self.assertGreater(len(pcm),80000)
            self.assertTrue(any(pcm))

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg integration tools not installed')
    def test_field_rate_deinterlacing_produces_distinct_50fps_frames(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            source=folder/'interlaced.ts'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',
                'testsrc2=size=320x180:rate=50:duration=2','-vf','tinterlace=interleave_top',
                '-c:v','mpeg2video','-flags','+ildct+ilme','-top','1','-f','mpegts',str(source)],check=True,timeout=15)
            cmd=app.command(folder,'cpu',0,50)
            cmd[cmd.index('pipe:0')]=str(source)
            subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=20)
            data=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                '-show_entries','stream=avg_frame_rate','-of','json',str(folder/'index.m3u8')]))
            self.assertEqual(data['streams'][0]['avg_frame_rate'],'50/1')
            hashes=subprocess.check_output(['ffmpeg','-v','error','-i',str(folder/'index.m3u8'),
                '-map','0:v:0','-f','framemd5','-'],timeout=15).decode()
            frames=[line.split(',')[-1].strip() for line in hashes.splitlines() if not line.startswith('#')]
            self.assertGreaterEqual(len(frames),96)
            self.assertGreater(len(set(frames)),len(frames)*0.95)

    def test_session_limit_does_not_evict_active_viewer(self):
        app.SESSIONS.update({str(i):Mock() for i in range(app.MAX_SESSIONS)})
        with patch.object(app, 'Playback') as playback:
            code, _ = self.request('/api/play', {'channel':CHANNEL, 'mode':'cpu','frame_rate':50})
            self.assertEqual(code, 429)
            self.assertEqual(len(app.SESSIONS), app.MAX_SESSIONS)
            playback.assert_not_called()

    def test_hls_cannot_read_logs_or_files_outside_session(self):
        with tempfile.TemporaryDirectory() as folder:
            item = Mock(folder=Path(folder), last_seen=0)
            app.SESSIONS[CHANNEL] = item
            (item.folder/'index.m3u8').write_text('#EXTM3U\n')
            (item.folder/'encoder.log').write_text('internal diagnostic')
            self.assertEqual(self.request('/hls/'+CHANNEL+'/index.m3u8')[0],200)
            for suffix in ('encoder.log','../server.py','%2e%2e/server.py'):
                code, data=self.request('/hls/'+CHANNEL+'/'+suffix)
                self.assertEqual(code,404)
                self.assertNotIn(b'internal diagnostic',data)
            self.assertGreater(item.last_seen,0)

    def test_idle_cleanup_preserves_recent_viewer(self):
        stale=Mock(last_seen=time.monotonic()-70)
        active=Mock(last_seen=time.monotonic())
        app.SESSIONS.update(stale=stale,active=active)
        app.reap_once()
        self.assertNotIn('stale',app.SESSIONS)
        self.assertIn('active',app.SESSIONS)
        stale.stop.assert_called_once()
        active.stop.assert_not_called()

    def test_stop_is_idempotent(self):
        playback=Mock()
        app.SESSIONS[CHANNEL]=playback
        self.assertEqual(self.request('/api/stop',{'id':CHANNEL})[0],200)
        self.assertEqual(self.request('/api/stop',{'id':CHANNEL})[0],200)
        playback.stop.assert_called_once()

    def test_successful_start_and_missing_ffmpeg(self):
        playback=Mock(id=CHANNEL)
        with patch.object(app, 'Playback', return_value=playback):
            code, data=self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','frame_rate':50})
            self.assertEqual(code,200)
            self.assertEqual(json.loads(data)['id'],CHANNEL)
        app.SESSIONS.clear()
        with patch.object(app,'Playback',side_effect=FileNotFoundError):
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','frame_rate':50})[0],503)

    def test_settings_save_persists_without_revealing_password(self):
        app.CACHE.update(at=time.monotonic(),channels=[{'old':'channel'}])
        old=Mock()
        app.SESSIONS['old']=old
        candidate={'url':'http://tv.example:9981/','username':'viewer','password':'test-only-secret'}
        code, data=self.request('/api/settings',candidate)
        self.assertEqual(code,200)
        self.assertNotIn(b'test-only-secret',data)
        self.assertTrue(json.loads(data)['has_password'])
        self.assertEqual(json.loads(app.SETTINGS_FILE.read_text())['password'],'test-only-secret')
        self.assertEqual(app.SETTINGS_FILE.stat().st_mode & 0o777,0o600)
        env=os.environ.copy()
        env['DATA_DIR']=str(app.DATA_DIR)
        code=('import runpy,json; a=runpy.run_path('+repr(str(Path(app.__file__).resolve()))+'); '
              'print(json.dumps(a["public_settings"]())); a["cleanup"]()')
        restored=json.loads(subprocess.check_output([sys.executable,'-c',code],env=env))
        self.assertEqual(restored['url'],'http://tv.example:9981')
        self.assertTrue(restored['has_password'])
        self.assertNotIn('password',restored)
        self.assertEqual(self.request('/api/settings')[1].find(b'test-only-secret'),-1)
        self.assertEqual(app.CACHE['at'],0)
        self.assertFalse(app.SESSIONS)
        old.stop.assert_called_once()
        self.assertEqual(self.request('/data/connection.json')[0],404)

    def test_visibility_is_shared_and_restored_after_server_restart(self):
        app.CONFIG['url']='http://shared.example:9981'
        first=json.loads(self.request('/api/channel-visibility')[1])
        code,data=self.request('/api/channel-visibility',{**first,'hidden':[CHANNEL]})
        self.assertEqual(code,200)
        saved=json.loads(data)
        # Independent HTTP client, without cookies or browser storage.
        with urlopen(self.base+'/api/channel-visibility') as response:
            received=json.load(response)
            self.assertEqual({k:v for k,v in received.items() if k!='catalog_revision'},saved)
            self.assertRegex(received['catalog_revision'],r'^[a-f0-9]{64}$')
        env={**os.environ,'DATA_DIR':str(app.DATA_DIR),'TVH_URL':app.CONFIG['url']}
        code=('import runpy,json; a=runpy.run_path('+repr(str(Path(app.__file__).resolve()))+'); '
              'print(json.dumps(a["visibility_snapshot"]())); a["cleanup"]()')
        self.assertEqual(json.loads(subprocess.check_output([sys.executable,'-c',code],env=env)),saved)
        self.assertEqual(app.VISIBILITY_FILE.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.request('/data/channel-visibility.json')[0],404)

    def test_visibility_rejects_stale_updates_and_scopes_each_tvh_server(self):
        original=json.loads(self.request('/api/channel-visibility')[1])
        self.assertEqual(self.request('/api/channel-visibility',{**original,'hidden':[CHANNEL]})[0],200)
        self.assertEqual(self.request('/api/channel-visibility',{**original,'hidden':[]})[0],409)
        self.assertEqual(json.loads(self.request('/api/channel-visibility')[1])['hidden'],[CHANNEL])
        url=app.CONFIG['url'];app.CONFIG['url']='http://another.example:9981'
        other=json.loads(self.request('/api/channel-visibility')[1])
        self.assertEqual(other['hidden'],[])
        self.assertNotEqual(other['scope'],original['scope'])
        self.assertEqual(self.request('/api/channel-visibility',{**original,'revision':1,'hidden':[]})[0],409)
        app.CONFIG['url']=url
        self.assertEqual(json.loads(self.request('/api/channel-visibility')[1])['hidden'],[CHANNEL])

    def test_visibility_validates_and_can_save_all_279_channels_atomically(self):
        state=json.loads(self.request('/api/channel-visibility')[1])
        for hidden in ('all',[True],['../data'],[CHANNEL,12]):
            self.assertEqual(self.request('/api/channel-visibility',{**state,'hidden':hidden})[0],400)
        self.assertEqual(self.request('/api/channel-visibility',{**state,'hidden':[],'revision':True})[0],400)
        self.assertEqual(self.request('/api/channel-visibility',{**state,'hidden':[]},'http://foreign.example')[0],403)
        hidden=[f'{i:032x}' for i in range(279)]
        self.assertGreater(len(json.dumps({**state,'hidden':hidden})),8192)
        self.assertEqual(self.request('/api/channel-visibility',{**state,'hidden':hidden})[0],200)
        saved=app.visibility_snapshot()
        with patch.object(app.os,'replace',side_effect=PermissionError):
            self.assertEqual(self.request('/api/channel-visibility',{**saved,'hidden':[]})[0],500)
        self.assertEqual(app.visibility_snapshot(),saved)
        self.assertEqual(list(app.DATA_DIR.glob('.visibility-*')),[])

    def test_saved_password_is_only_kept_for_the_same_server_and_user(self):
        app.CONFIG.update(url='http://tv.example:9981',username='viewer',password='test-secret')
        same=app.candidate_settings({'url':'http://tv.example:9981/','username':'viewer'})
        self.assertEqual(same['password'],'test-secret')
        changed=app.candidate_settings({'url':'http://different.example:9981','username':'viewer'})
        self.assertEqual(changed['password'],'')
        changed_user=app.candidate_settings({'url':'http://tv.example:9981','username':'another'})
        self.assertEqual(changed_user['password'],'')
        clear=app.candidate_settings({'url':'http://tv.example:9981','username':'viewer','clear_password':True})
        self.assertEqual(clear['password'],'')

    def test_invalid_addresses_are_not_saved(self):
        for value in ('file:///etc/passwd','http://user:secret@tv.example','http://tv.example?password=secret',
                      'http://tv.example/#fragment','http://tv.example:999999',''):
            code,data=self.request('/api/settings',{'url':value})
            self.assertEqual(code,400)
            self.assertNotIn(b'secret',data)
        self.assertFalse(app.SETTINGS_FILE.exists())

    def test_foreign_origin_cannot_change_settings(self):
        code,_=self.request('/api/settings',{'url':'http://tv.example'},'http://foreign.example')
        self.assertEqual(code,403)
        self.assertFalse(app.SETTINGS_FILE.exists())

    def test_connection_test_does_not_change_saved_settings(self):
        original=app.connection_snapshot()
        with patch.object(app,'fetch_channels',return_value=[{'id':CHANNEL}]) as fetch:
            code,data=self.request('/api/settings/test',{'url':'http://tv.example:9981','password':'temporary-secret'})
            self.assertEqual(code,200)
            self.assertEqual(json.loads(data)['channels'],1)
            self.assertEqual(fetch.call_args.args[0]['password'],'temporary-secret')
            self.assertNotIn(b'temporary-secret',data)
        self.assertEqual(app.connection_snapshot(),original)
        self.assertFalse(app.SETTINGS_FILE.exists())

    def test_write_failure_does_not_replace_current_connection(self):
        original=app.connection_snapshot()
        with patch.object(app.os,'replace',side_effect=PermissionError):
            self.assertEqual(self.request('/api/settings',{'url':'http://tv.example:9981'})[0],500)
        self.assertEqual(app.connection_snapshot(),original)

    def test_http_basic_and_sha256_digest_authentication(self):
        class AuthServer(BaseHTTPRequestHandler):
            mode='basic'
            def log_message(self,*args):
                pass
            def do_GET(self):
                authorization=self.headers.get('Authorization','')
                valid=False
                if self.mode=='basic':
                    valid=authorization=='Basic '+base64.b64encode(b'viewer:test-secret').decode()
                elif authorization.startswith('Digest '):
                    fields=dict((key,quoted or bare) for key,quoted,bare in re.findall(r'(\w+)=(?:"([^"]*)"|([^,\s]+))',authorization))
                    H=lambda value:hashlib.sha256(value.encode()).hexdigest()
                    ha1=H('viewer:Tvheadend:test-secret')
                    ha2=H('GET:'+self.path)
                    expected=H(':'.join([ha1,'test-nonce',fields.get('nc',''),fields.get('cnonce',''),'auth',ha2]))
                    valid=(fields.get('response')==expected and fields.get('username')=='viewer' and fields.get('uri')==self.path)
                if not valid:
                    self.send_response(401)
                    challenge='Basic realm="Tvheadend"' if self.mode=='basic' else 'Digest realm="Tvheadend", nonce="test-nonce", algorithm=SHA-256, qop="auth"'
                    self.send_header('WWW-Authenticate',challenge)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.end_headers()
                self.wfile.write(json.dumps({'entries':[{'uuid':CHANNEL,'enabled':True,'name':'Test','number':81}]}).encode())
        fake=ThreadingHTTPServer(('127.0.0.1',0),AuthServer)
        threading.Thread(target=fake.serve_forever,daemon=True).start()
        try:
            for auth in ('basic','digest'):
                AuthServer.mode=auth
                code,data=self.request('/api/settings/test',{'url':f'http://127.0.0.1:{fake.server_port}','username':'viewer','password':'test-secret'})
                self.assertEqual(code,200,(auth,data))
                self.assertEqual(json.loads(data)['channels'],1)
            code,data=self.request('/api/settings/test',{'url':f'http://127.0.0.1:{fake.server_port}','username':'viewer','password':'wrong'})
            self.assertEqual(code,502)
            self.assertIn(b'401',data)
            self.assertNotIn(b'wrong',data)
        finally:
            fake.shutdown()
            fake.server_close()

    def test_redirect_does_not_forward_credentials(self):
        class RedirectServer(BaseHTTPRequestHandler):
            requests=0
            def log_message(self,*args):pass
            def do_GET(self):
                type(self).requests+=1
                self.send_response(302)
                self.send_header('Location','/must-not-follow')
                self.end_headers()
        fake=ThreadingHTTPServer(('127.0.0.1',0),RedirectServer)
        threading.Thread(target=fake.serve_forever,daemon=True).start()
        try:
            code,_=self.request('/api/settings/test',{'url':f'http://127.0.0.1:{fake.server_port}','username':'viewer','password':'test-secret'})
            self.assertEqual(code,502)
            self.assertEqual(RedirectServer.requests,1)
        finally:
            fake.shutdown()
            fake.server_close()


if __name__=='__main__':
    unittest.main()
