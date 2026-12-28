"""Auto GPU composition must validate pixels and retain the existing fallback."""
from pathlib import Path
from types import SimpleNamespace
import tempfile,subprocess,unittest
from unittest.mock import patch
import test_access
from test_access import app

def pixels():
 size=128*96*3//2;data=bytearray((bytes([64])*(128*96)+bytes([128])*(128*96//2))*4)
 for n,value in enumerate((235,150,64,235)):data[n*size+24*128+24]=value
 return bytes(data)

class DvbGpuTests(unittest.TestCase):
 def test_pixel_checks_require_alpha_clear_and_background(self):
  self.assertTrue(app.dvb_overlay_pixels_valid(pixels()))
  for where in (24*128+24,2*(128*96*3//2)+24*128+24,2*128+2):
   bad=bytearray(pixels());bad[where]=0;self.assertFalse(app.dvb_overlay_pixels_valid(bytes(bad)))
  self.assertFalse(app.dvb_overlay_pixels_valid(pixels()[:-1]))
 def test_probe_actual_command_bounded_and_temporary_inputs_removed(self):
  paths=[]
  def check(args,**kw):
   for i,item in enumerate(args[:-1]):
    if item=='-i':
     file=Path(args[i+1]);self.assertTrue(file.is_file());paths.append(file)
   graph=args[args.index('-filter_complex')+1];self.assertIn('overlay_vaapi=',graph);self.assertIn('w=128:h=96',graph);self.assertIn('repeatlast=0',graph);self.assertEqual(kw['timeout'],5);self.assertIn('-frames:v',args)
   return SimpleNamespace(returncode=0,stdout=pixels(),stderr=b'')
  with patch.object(app.subprocess,'run',side_effect=check):self.assertTrue(app._dvb_overlay_probe('/dev/dri/renderD128'))
  self.assertTrue(paths);self.assertTrue(all(not p.exists() for p in paths))
 def test_failed_probe_timeout_and_wrong_alpha_fall_back(self):
  for result in (SimpleNamespace(returncode=1,stdout=pixels()),SimpleNamespace(returncode=0,stdout=b'bad')):
   with patch.object(app.subprocess,'run',return_value=result):self.assertFalse(app._dvb_overlay_probe('/dev/mock'))
  with patch.object(app.subprocess,'run',side_effect=subprocess.TimeoutExpired('synthetic',5)):self.assertFalse(app._dvb_overlay_probe('/dev/mock'))
 def test_disabled_override_never_probes(self):
  with patch.dict(app.os.environ,{'TAOHUB_DVB_GPU_OVERLAY':'0'}),patch.object(app,'_intel_dvb_overlay_capability') as probe:
   self.assertFalse(app.intel_dvb_overlay_available());probe.assert_not_called()
 def test_gpu_graph_keeps_video_on_device_and_preserves_clear_geometry(self):
  with patch.object(app,'intel_dvb_overlay_available',return_value=True):
   for height,width in ((1080,1920),(720,1280)):
    for sub_canvas in ((720,576),None):
     args=app.command(Path('/tmp'),'vaapi',subtitle=1,canvas=(1920,1080),subtitle_canvas=sub_canvas,subtitle_codec='dvb_subtitle',deinterlacer='vaapi_bob',max_height=height,frame_rate='60000/1001')
     graph=args[args.index('-filter_complex')+1]
     self.assertIn(f'[0:s:1]scale={width}:{height}:flags=bilinear,setsar=1,format=bgra,hwupload',graph)
     self.assertIn(f'overlay_vaapi=x=0:y=0:w={width}:h={height}:',graph)
     self.assertIn('scale_vaapi=',graph)
     self.assertNotIn('hwdownload',graph)
     self.assertIn('eof_action=pass:repeatlast=0:shortest=0',graph)
     self.assertEqual(args[args.index('-r')+1],'60000/1001')
     self.assertIn('h264_vaapi',args)
 def test_unsupported_and_non_dvb_leave_previous_paths(self):
  for codec,available in (('dvb_subtitle',False),('arib_caption',True)):
   with patch.object(app,'intel_dvb_overlay_available',return_value=available):
    args=app.command(Path('/tmp'),'vaapi',subtitle=0,canvas=(1920,1080),subtitle_codec=codec,deinterlacer='vaapi_bob')
    graph=args[args.index('-filter_complex')+1];self.assertIn('hwdownload',graph);self.assertNotIn('overlay_vaapi=',graph)
  with patch.object(app,'intel_dvb_overlay_available',return_value=True):
   args=app.command(Path('/tmp'),'cpu',subtitle=0,canvas=(1920,1080),subtitle_codec='dvb_subtitle');self.assertNotIn('overlay_vaapi=',args[args.index('-filter_complex')+1])
 def test_capability_cached_and_missing_device_does_not_invoke_ffmpeg(self):
  app._intel_dvb_overlay_capability.cache_clear()
  with tempfile.TemporaryDirectory() as folder:
   with patch.object(app,'_dvb_overlay_probe') as probe:
    self.assertFalse(app._intel_dvb_overlay_capability(folder+'/missing',0));probe.assert_not_called()
  app._intel_dvb_overlay_capability.cache_clear()
