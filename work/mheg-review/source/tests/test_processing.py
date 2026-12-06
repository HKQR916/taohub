"""Selectable deinterlacers, default captions, and CPU-only media output."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import test_access as base
from test_access import app, CHANNEL
from access import DEFAULT_PLAYBACK, validate_preferences

class ProcessingTests(unittest.TestCase):
    def test_software_choices_and_progressive_bypass(self):
        for algorithm in ('bwdif','yadif','bob'):
            args=app.command(Path('/tmp'),'cpu',deinterlacer=algorithm,processing={'deinterlace':'send_field'})
            vf=args[args.index('-vf')+1]
            self.assertIn('separatefields' if algorithm=='bob' else algorithm+'=mode=send_field',vf)
            args=app.command(Path('/tmp'),'cpu',deinterlacer=algorithm,processing={'deinterlace':'none'})
            self.assertTrue(args[args.index('-vf')+1].startswith('null,'))
            self.assertNotIn('-hwaccel',args)

    def test_intel_bob_gpu_pipeline_and_subtitle_transfer_boundary(self):
        args=app.command(Path('/tmp'),'vaapi',deinterlacer='vaapi_bob',processing={'deinterlace':'send_field'})
        self.assertEqual(args[args.index('-hwaccel_output_format')+1],'vaapi')
        vf=args[args.index('-vf')+1]
        self.assertIn('deinterlace_vaapi=mode=bob:rate=field:auto=1',vf)
        self.assertIn('scale_vaapi=',vf);self.assertNotIn('hwdownload',vf);self.assertNotIn('hwupload',vf)
        with patch.object(app,'intel_dvb_overlay_available',return_value=False):
            args=app.command(Path('/tmp'),'vaapi',deinterlacer='vaapi_bob',processing={'deinterlace':'send_frame'},subtitle=0,canvas=(1920,1080),max_height=720)
        graph=args[args.index('-filter_complex')+1]
        self.assertIn('rate=frame',graph);self.assertIn('hwdownload,format=nv12',graph)
        self.assertIn('[0:s:0]scale=1280:720',graph);self.assertIn('hwupload[picture]',graph)
        args=app.command(Path('/tmp'),'vaapi',deinterlacer='vaapi_bob',processing={'deinterlace':'none'})
        self.assertNotIn('deinterlace_vaapi',args[args.index('-vf')+1])

    def test_cpu_bob_default_and_explicit_off_preferences(self):
        for value in (None,0,1,'default'):
            self.assertEqual(validate_preferences({'subtitle':value,'deinterlacer':'bob'}),{'subtitle':value,'deinterlacer':'bob'})
        for value in ('sh;evil',[],True):
            with self.assertRaises(ValueError):validate_preferences({'deinterlacer':value})

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg unavailable')
    def test_cpu_yadif_and_bob_real_50_5994_60fps_hls(self):
        for algorithm in ('yadif','bob'):
            for field_rate in ('50','60000/1001','60'):
                with self.subTest(algorithm=algorithm,rate=field_rate),tempfile.TemporaryDirectory() as folder:
                    folder=Path(folder);source=folder/'source.ts'
                    subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i',f'testsrc2=size=320x180:rate={field_rate}:duration=2',
                                    '-vf','tinterlace=interleave_top','-c:v','mpeg2video','-flags','+ildct+ilme','-top','1','-f','mpegts',str(source)],check=True,timeout=15)
                    args=app.command(folder,'cpu',frame_rate=field_rate,processing={'deinterlace':'send_field'},deinterlacer=algorithm,bitrate_kbps=500)
                    args[args.index('pipe:0')]=str(source)
                    subprocess.run(args,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=30)
                    stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=avg_frame_rate,field_order,height','-of','json',str(folder/'index.m3u8')]))['streams'][0]
                    self.assertEqual(app.Fraction(stream['avg_frame_rate']),app.Fraction(field_rate));self.assertEqual(stream['height'],180)
                    decoded=json.loads(subprocess.check_output([app.FFPROBE,'-v','error','-read_intervals','%+0.2','-select_streams','v:0','-show_frames','-show_entries','frame=interlaced_frame','-of','json',str(folder/'index.m3u8')]))['frames']
                    self.assertTrue(decoded);self.assertTrue(all(frame.get('interlaced_frame')==0 for frame in decoded))

class ProcessingHTTPTests(unittest.TestCase):
    setUpClass=classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(base.AccessTests.tearDownClass.__func__)
    setUp=base.AccessTests.setUp
    tearDown=base.AccessTests.tearDown
    request=base.AccessTests.request

    def test_default_captions_persist_cross_device_and_stay_per_account(self):
        settings=dict(subtitle_mode='auto',subtitle_language='jpn',deinterlacer='bob')
        self.assertEqual(self.request('/api/playback-defaults',settings,user='viewer')[0],200)
        self.assertEqual(json.loads(self.request('/api/playback-defaults',user='viewer')[1])['settings'],settings)
        self.assertEqual(json.loads(self.request('/api/playback-defaults',user='other')[1])['settings'],DEFAULT_PLAYBACK)
        self.assertEqual(app.Access(self.temp.name).playback_defaults('viewer'),settings)
        self.assertEqual(self.access.defaults_path.stat().st_mode&0o777,0o600)
        self.assertEqual(self.request('/api/playback-defaults')[0],401)
        self.access.config['trusted_cidrs']=['127.0.0.1/32']
        self.assertEqual(json.loads(self.request('/api/playback-defaults')[1])['scope'],'device')
        self.assertEqual(self.request('/api/playback-defaults',settings)[0],403)
        self.assertEqual(self.request('/api/playback-defaults',{'subtitle_mode':'invalid'},user='viewer')[0],400)

    def test_auto_subtitles_choose_language_fallback_and_skip_unsupported_arib(self):
        info=dict(audio_tracks=1,source_frame_rate='25',scan_known=True,interlaced=True,width=1920,height=1080,
                  subtitles=[dict(index=0,codec='arib_caption',language='jpn'),dict(index=1,codec='dvb_subtitle',language='eng'),dict(index=2,codec='dvb_subtitle',language='zho')])
        with patch.object(app,'track_info',return_value=info),patch.object(app,'arib_decoder_available',return_value=False),patch.object(app,'Playback') as playback:
            for language,want in [('chi',2),('jpn',1),('any',1)]:
                playback.return_value.id=CHANNEL
                self.assertEqual(self.request('/api/play',dict(channel=CHANNEL,mode='cpu',subtitle='auto',subtitle_language=language,deinterlacer='bob'),user='admin')[0],200)
                self.assertEqual(playback.call_args.args[4],want);self.assertEqual(playback.call_args.kwargs['deinterlacer'],'bob')
        with patch.object(app,'Playback') as playback:
            playback.return_value.id=CHANNEL
            self.assertEqual(self.request('/api/play',dict(channel=CHANNEL,mode='cpu',subtitle='auto'),user='admin')[0],200)
            self.assertIsNone(playback.call_args.args[4]) # Missing subtitles are not an error.

    def test_bad_algorithms_cpu_hardware_mismatch_and_limits(self):
        with patch.object(app,'Playback') as playback:
            for value in ('invalid',[],True):
                self.assertEqual(self.request('/api/play',dict(channel=CHANNEL,mode='cpu',deinterlacer=value),user='viewer')[0],400)
            self.assertEqual(self.request('/api/play',dict(channel=CHANNEL,mode='cpu',deinterlacer='vaapi_bob'),user='viewer')[0],400)
            playback.assert_not_called();playback.return_value.id=CHANNEL
            self.assertEqual(self.request('/api/play',dict(channel=CHANNEL,mode='cpu',deinterlacer='bob',bitrate_kbps=8000),user='viewer')[0],200)
            self.assertEqual(playback.call_args.args[3],'25');self.assertEqual(playback.call_args.args[7],2000)
            self.assertEqual(playback.call_args.kwargs['max_height'],480)

if __name__=='__main__':unittest.main()
