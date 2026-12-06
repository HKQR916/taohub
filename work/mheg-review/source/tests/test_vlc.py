"""External HLS exports reuse normal ownership, expiry and revocation boundaries."""
import io,json,time,tempfile,unittest,os,subprocess,runpy,base64
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import test_access as fixture
from test_access import app,CHANNEL
from tvh_profiles import rewrite_urls

class VlcTests(unittest.TestCase):
 setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
 tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
 setUp=fixture.AccessTests.setUp
 tearDown=fixture.AccessTests.tearDown
 request=fixture.AccessTests.request
 def item(self,folder,protected=True):
  for i in range(3):(folder/f'seg{i:08d}.ts').write_bytes(b'synthetic')
  (folder/'index.m3u8').write_text('#EXTM3U\n'+''.join(f'#EXTINF:2.0,\nseg{i:08d}.ts\n' for i in range(3)))
  item=app.Playback.__new__(app.Playback);item.id=CHANNEL;item.media_token='d'*48;item.owner='account:viewer';item.channel=CHANNEL;item.folder=folder;item.protected=protected;item.created=time.monotonic();item.error=None;item.proc=Mock();item.proc.poll.return_value=None;item.output={'codec':'h264'}
  app.SESSIONS[CHANNEL]=item;return item
 def test_owned_export_is_cookie_free_but_not_a_general_api_credential(self):
  with tempfile.TemporaryDirectory() as d,patch.object(app,'upstream') as upstream:
   item=self.item(Path(d));code,data,_=self.request('/api/session/'+CHANNEL,user='viewer');self.assertEqual(code,200)
   url=json.loads(data)['external']['url'];self.assertEqual(url,'/hls/'+CHANNEL+'/'+'d'*48+'/index.m3u8')
   self.assertEqual(self.request('/api/session/'+CHANNEL)[0],401);self.assertEqual(self.request('/api/session/'+CHANNEL,user='other')[0],404)
   self.assertEqual(self.request(url)[0],200);self.assertGreater(item.last_seen,0)
   self.assertEqual(self.request(url.replace('d'*48,'e'*48))[0],404)
   self.assertEqual(self.request('/api/me',headers={'Authorization':'Bearer '+'d'*48})[0],401)
   self.access.config['accounts'][1]['enabled']=False;self.assertEqual(self.request(url)[0],404);upstream.assert_not_called()
 def test_expiry_stop_and_unprotected_external_urls_remain_session_scoped(self):
  self.access.config['enabled']=False
  with tempfile.TemporaryDirectory() as d:
   item=self.item(Path(d),False);state=item.status();self.assertNotIn('d'*48,state['url']);url=state['external']['url'];self.assertIn('d'*48,url);self.assertEqual(self.request(url)[0],200)
   app.SESSIONS.clear();self.assertEqual(self.request(url)[0],404)
 def test_nested_export_uses_its_selected_tvh_profile(self):
  value={'external':{'url':'/hls/'+CHANNEL+'/'+'d'*48+'/master.m3u8'}}
  self.assertEqual(rewrite_urls(value,'e'*32)['external']['url'],'/tvh/'+'e'*32+value['external']['url'])
 def test_setup_files_are_explicit_authenticated_downloads(self):
  for path in ('/vlc.js','/vlc-launcher/linux.sh','/vlc-launcher/windows.ps1','/vlc-launcher/macos.command'):
   self.assertEqual(self.request(path)[0],401);code,data,headers=self.request(path,user='viewer');self.assertEqual(code,200)
   if path.endswith('.js'):continue
   self.assertEqual(headers['Content-Type'],'application/octet-stream');self.assertNotIn(b'fixture-password',data)
  self.assertEqual(self.request('/vlc-launcher/../../server.py',user='viewer')[0],404)

class LinuxLauncherTests(unittest.TestCase):
 def test_isolated_setup_uri_validation_and_uninstall_without_real_association(self):
  with tempfile.TemporaryDirectory(prefix='vlc setup space ') as d:
   home=Path(d);tools=home/'tools';tools.mkdir()
   for name in ('vlc','xdg-mime'):
    p=tools/name;p.write_text('#!/bin/sh\nexit 0\n');p.chmod(0o755)
   env={**os.environ,'HOME':d,'PATH':str(tools)+':'+os.environ['PATH']};setup=Path(__file__).resolve().parents[1]/'web/vlc-launcher/linux.sh'
   r=subprocess.run(['bash',str(setup)],env=env,capture_output=True,text=True,timeout=10);self.assertEqual(r.returncode,0,r.stderr)
   handler=home/'.local/share/taohub-vlc/launcher.py';module=runpy.run_path(str(handler));url='https://tv.example/hls/'+'a'*32+'/'+'b'*48+'/index.m3u8'
   def link(value):return 'taohub-vlc://open/'+base64.urlsafe_b64encode(value.encode()).decode().rstrip('=')
   self.assertEqual(module['stream_url'](link(url)),url)
   for bad in ['file:///etc/passwd',url+' --sout=bad',url+'\n',url+'?a=b',url.replace('tv.example','u:p@tv.example'),url.replace('tv.example','tv.example:0')]:
    with self.assertRaises(ValueError):module['stream_url'](link(bad))
   self.assertIn('vlc setup space ',(home/'.local/share/applications/taohub-vlc.desktop').read_text())
   r=subprocess.run(['bash',str(setup),'--uninstall'],env=env,capture_output=True,text=True,timeout=10);self.assertEqual(r.returncode,0);self.assertFalse(handler.exists())
