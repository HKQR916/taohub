"""Audio-only TV bypasses video processing while retaining channel/account policy."""
import io,json,subprocess,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import test_access as fixture
from access import DEFAULT_LIMITS,validate_preferences
app=fixture.app
INFO=dict(has_video=True,has_audio=True,audio_only=False,audio_tracks=1,audio_codecs=['aac'],video_codec='cavs',video_profile=72,width=0,height=0,subtitles=[],scan_known=False)

class AudioOnlyTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.access=app.Access(self.temp.name);self.patch=patch.object(app,'ACCESS',self.access);self.patch.start();self.addCleanup(self.patch.stop)
  self.principal=dict(limits={**DEFAULT_LIMITS,'codecs':['h265']})
 def test_audio_selection_needs_no_video_decoder_probe_or_translation(self):
  with patch.object(app,'intel_bob_capability') as gpu,patch.object(app,'resolve_processing') as video,patch.object(app,'broadcast_decoder_capabilities') as caps:
   options=app.playback_options(dict(codec='audio',audio_bitrate_kbps=64),INFO,self.principal,{})
   self.assertEqual((options['mode'],options['bitrate_kbps'],options['subtitle'],options['translation']),('audio',64,None,None));gpu.assert_not_called();video.assert_not_called();caps.assert_not_called()
  self.assertEqual(validate_preferences(dict(codec='audio',audio_bitrate_kbps=64))['audio_bitrate_kbps'],64)
 def test_audio_bitrate_bounds_and_missing_audio(self):
  for value in [True,31,257,'64']:
   with self.assertRaises(ValueError):app.playback_options(dict(codec='audio',audio_bitrate_kbps=value),INFO,self.principal,{})
  with self.assertRaises(app.PlaybackUnavailable):app.playback_options(dict(codec='audio'),{**INFO,'audio_tracks':0},self.principal,{})
 def test_real_tv_transport_outputs_only_aac_and_requested_bitrate(self):
  payload=subprocess.check_output(['/usr/bin/ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=25:duration=6','-f','lavfi','-i','sine=frequency=997:sample_rate=48000:duration=6','-c:v','mpeg2video','-c:a','mp2','-f','mpegts','-'])
  for bitrate in [32,64,128]:
   folder=Path(self.temp.name)/str(bitrate);folder.mkdir()
   with patch.object(app,'FFMPEG','/usr/bin/ffmpeg'):command=app.command(folder,'audio',bitrate_kbps=bitrate)
   self.assertIn('-vn',command);self.assertNotIn('-c:v',command);self.assertNotIn('-vf',command);self.assertEqual(command[command.index('-b:a')+1],str(bitrate)+'k')
   subprocess.run(command,input=payload,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=20,check=True)
   result=json.loads(subprocess.check_output(['/usr/bin/ffprobe','-v','error','-show_streams','-of','json',str(folder/'index.m3u8')]))
   self.assertEqual([s['codec_type'] for s in result['streams']],['audio']);self.assertEqual(result['streams'][0]['codec_name'],'aac')

class AudioHTTPTests(unittest.TestCase):
 setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
 tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
 setUp=fixture.AccessTests.setUp
 tearDown=fixture.AccessTests.tearDown
 request=fixture.AccessTests.request
 def test_audio_play_and_preference_preserve_ownership_and_login(self):
  with patch.object(app,'Playback',return_value=SimpleNamespace(id='audio-fixture',owner=None)) as playback:
   body=dict(channel=fixture.CHANNEL,codec='audio',audio_bitrate_kbps=64)
   self.assertEqual(self.request('/api/play',body)[0],401);playback.assert_not_called()
   self.assertEqual(self.request('/api/play',body,user='viewer')[0],200)
   self.assertEqual(playback.call_args.args[1],'audio');self.assertEqual(playback.call_args.args[7],64)
   self.assertEqual(app.SESSIONS['audio-fixture'].owner,'account:viewer')
   self.assertEqual(self.request('/api/preferences',dict(channel=fixture.CHANNEL,settings=dict(codec='audio',audio_bitrate_kbps=64)),user='viewer')[0],200)
