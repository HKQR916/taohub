"""Copy-only DVB ordering, scoped startup, raw datacast feed and owned cleanup."""
import io,tempfile,subprocess,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from test_access import app

def process():
 return SimpleNamespace(stdin=io.BytesIO(),stdout=io.BytesIO(),poll=Mock(return_value=None),terminate=Mock(),wait=Mock(return_value=0),kill=Mock())

class DvbInterleaveTests(unittest.TestCase):
 def test_bounded_copy_command_preserves_track_indices(self):
  args=app.dvb_interleave_command();self.assertEqual(args[args.index('-c')+1],'copy')
  self.assertEqual([args[i+1] for i,x in enumerate(args) if x=='-map'],['0:v:0','0:a?','0:s?'])
  for f,v in (('-thread_queue_size','512'),('-max_interleave_delta','4000000'),('-max_muxing_queue_size','4096'),('-muxing_queue_data_threshold','16777216')):self.assertEqual(args[args.index(f)+1],v)
  self.assertEqual(args[args.index('-i')+1],'pipe:0');self.assertEqual(args[-1],'pipe:1')
  for f in ('-copyts','-itsoffset','-vf'):self.assertNotIn(f,args)
  seek=app.dvb_interleave_command('http://127.0.0.1:9/rec',('-readrate','1','-ss','12.5'))
  i=seek.index('-i');self.assertEqual(seek[i+1],'http://127.0.0.1:9/rec')
  self.assertEqual(seek[i-4:i],['-readrate','1','-ss','12.5'])
  self.assertEqual(seek[seek.index('-c')+1],'copy')
 def test_live_dvb_pipes_and_stops_both_processes(self):
  remux,encoder=process(),process()
  with tempfile.TemporaryDirectory() as root,patch.object(app,'WORK',Path(root)),patch.object(app,'intel_dvb_overlay_available',return_value=False),patch.object(app.subprocess,'Popen',side_effect=[remux,encoder]) as spawn,patch.object(app.threading,'Thread'):
   item=app.Playback('a'*32,'vaapi',0,subtitle=0,canvas=(1920,1080),deinterlacer='vaapi_bob')
   self.assertEqual(item.output['subtitle_clock'],'interleaved');self.assertIs(item.feed_input,remux.stdin)
   self.assertIs(spawn.call_args_list[1].kwargs['stdin'],remux.stdout);self.assertTrue(remux.stdout.closed)
   item.stop();remux.terminate.assert_called_once();encoder.terminate.assert_called_once();self.assertFalse(item.folder.exists())
 def test_non_dvb_and_opt_out_keep_original_path(self):
  for subtitle,codec,mode,override in ((None,'dvb_subtitle','vaapi','1'),(0,'arib_caption','vaapi','1'),(0,'dvb_subtitle','vaapi','0'),(None,'dvb_subtitle','audio','1')):
   proc=process()
   with self.subTest(codec=codec,subtitle=subtitle,override=override),tempfile.TemporaryDirectory() as root,patch.object(app,'WORK',Path(root)),patch.dict(app.os.environ,{'TAOHUB_DVB_INTERLEAVE':override}),patch.object(app,'intel_dvb_overlay_available',return_value=False),patch.object(app.subprocess,'Popen',return_value=proc) as spawn,patch.object(app.threading,'Thread'):
    item=app.Playback('a'*32,mode,0,subtitle=subtitle,canvas=(1920,1080),subtitle_codec=codec)
    spawn.assert_called_once();self.assertIsNone(item.interleaver);self.assertIs(item.feed_input,proc.stdin);item.stop()
 def test_recording_bridge_keeps_its_direct_seekable_input(self):
  class Recording(app.Playback):
   def encoder_command(self,*args):return ['ffmpeg','-ss','2','-i','http://127.0.0.1:9/recording','out']
  proc=process()
  with tempfile.TemporaryDirectory() as root,patch.object(app,'WORK',Path(root)),patch.object(app,'intel_dvb_overlay_available',return_value=False),patch.object(app.subprocess,'Popen',return_value=proc) as spawn,patch.object(app.threading,'Thread'):
   item=Recording('a'*32,'cpu',0,subtitle=0,canvas=(1920,1080));spawn.assert_called_once();self.assertIsNone(item.interleaver);item.stop()
 def test_failed_encoder_reaps_interleaver_and_temporary_folder(self):
  remux=process()
  with tempfile.TemporaryDirectory() as root,patch.object(app,'WORK',Path(root)),patch.object(app,'intel_dvb_overlay_available',return_value=False),patch.object(app.subprocess,'Popen',side_effect=[remux,OSError('fixture')]),patch.object(app.threading,'Thread'):
   with self.assertRaises(OSError):app.Playback('a'*32,'cpu',0,subtitle=0,canvas=(1920,1080))
   remux.terminate.assert_called_once();remux.wait.assert_called_once();self.assertTrue(remux.stdin.closed);self.assertTrue(remux.stdout.closed);self.assertEqual(list(Path(root).iterdir()),[])
 def test_datacast_gets_original_unmodified_ts(self):
  class Sink(io.BytesIO):
   def close(self):self.was_closed=True
  sink=Sink();decoder=Mock();item=app.Playback.__new__(app.Playback)
  item.channel='a'*32;item.connection={};item.closed=False;item.error=None;item.proc=process();item.feed_input=sink;item.datacast=decoder
  with patch.object(app,'upstream',return_value=io.BytesIO(b'original-synthetic-TS')):item.feed()
  self.assertEqual(sink.getvalue(),b'original-synthetic-TS');self.assertTrue(sink.was_closed);decoder.push.assert_called_once_with(b'original-synthetic-TS')
 def test_stop_escalation_is_bounded(self):
  proc=process();proc.wait.side_effect=[subprocess.TimeoutExpired('fixture',3),0]
  app.terminate_encoder(proc);proc.terminate.assert_called_once();proc.kill.assert_called_once();self.assertEqual(proc.wait.call_count,2)
  proc.poll.return_value=0;app.terminate_encoder(proc);self.assertEqual(proc.terminate.call_count,1);app.terminate_encoder(None)
