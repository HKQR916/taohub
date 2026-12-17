"""External HLS exports reuse normal ownership, expiry and revocation boundaries."""
import io,json,time,tempfile,unittest,os,subprocess,runpy,base64
from urllib.request import Request,urlopen
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import test_access as fixture
from test_access import app,CHANNEL
from tvh_profiles import rewrite_urls

class _FakeUpstream(io.BytesIO):
 def __init__(self,data,status=200,headers=None):
  super().__init__(data);self.status=status;self.headers=headers or {'Content-Type':'video/mp2t'}

class VlcTests(unittest.TestCase):
 setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
 tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
 setUp=fixture.AccessTests.setUp
 tearDown=fixture.AccessTests.tearDown
 request=fixture.AccessTests.request
 def item(self,folder,protected=True,raw_ts_allowed=True,recording=None,owner='account:admin'):
  for i in range(3):(folder/f'seg{i:08d}.ts').write_bytes(b'synthetic')
  (folder/'index.m3u8').write_text('#EXTM3U\n'+''.join(f'#EXTINF:2.0,\nseg{i:08d}.ts\n' for i in range(3)))
  item=app.Playback.__new__(app.Playback);item.id=CHANNEL;item.media_token='d'*48;item.owner=owner;item.channel=CHANNEL;item.folder=folder;item.protected=protected;item.created=time.monotonic();item.error=None;item.proc=Mock();item.proc.poll.return_value=None;item.output={'codec':'h264'};item.raw_ts_allowed=raw_ts_allowed;item.passthrough=False;item.recording=recording;item.connection=app.connection_snapshot()
  app.SESSIONS[CHANNEL]=item;return item
 def test_owned_export_is_cookie_free_but_not_a_general_api_credential(self):
  with tempfile.TemporaryDirectory() as d,patch.object(app,'upstream') as upstream:
   item=self.item(Path(d),owner='account:viewer');code,data,_=self.request('/api/session/'+CHANNEL,user='viewer');self.assertEqual(code,200)
   ext=json.loads(data)['external'];url=ext['url'];self.assertEqual(url,'/hls/'+CHANNEL+'/'+'d'*48+'/index.m3u8')
   self.assertNotIn('raw_url',ext)
   self.assertEqual(self.request('/api/session/'+CHANNEL)[0],401);self.assertEqual(self.request('/api/session/'+CHANNEL,user='other')[0],404)
   self.assertEqual(self.request(url)[0],200);self.assertGreater(item.last_seen,0)
   self.assertEqual(self.request(url.replace('d'*48,'e'*48))[0],404)
   self.assertEqual(self.request('/api/me',headers={'Authorization':'Bearer '+'d'*48})[0],401)
   self.access.config['accounts'][1]['enabled']=False;self.assertEqual(self.request(url)[0],404);upstream.assert_not_called()
 def test_live_raw_ts_passthrough_stops_transcoding_and_enforces_limits(self):
  with tempfile.TemporaryDirectory() as d,patch.object(app,'upstream') as upstream:
   item=self.item(Path(d),raw_ts_allowed=True,owner='account:viewer')
   raw_url='/ts/'+CHANNEL+'/'+'d'*48+'/stream.ts'
   code,data,_=self.request('/api/session/'+CHANNEL,user='viewer');self.assertEqual(code,200)
   self.assertNotIn('raw_url',json.loads(data)['external'])
   self.assertEqual(self.request(raw_url)[0],404);upstream.assert_not_called()
   item.owner='account:admin';item.proc.poll.return_value=None
   code,data,_=self.request('/api/session/'+CHANNEL,user='admin');self.assertEqual(code,200)
   self.assertEqual(json.loads(data)['external']['raw_url'],raw_url)
   with urlopen(Request(self.base+raw_url,method='HEAD')) as r:
    self.assertEqual(r.status,200);self.assertEqual(r.headers['Content-Type'],'video/mp2t')
   upstream.assert_not_called()
   upstream.return_value=_FakeUpstream(b'\x47\x00\x11\x10rawts')
   code,body,headers=self.request(raw_url);self.assertEqual(code,200);self.assertEqual(body,b'\x47\x00\x11\x10rawts')
   self.assertEqual(headers['Content-Type'],'video/mp2t');self.assertEqual(headers['Accept-Ranges'],'none')
   self.assertTrue(item.passthrough);item.proc.terminate.assert_called()
   upstream.assert_called_once()
   self.assertEqual(upstream.call_args.args[0],'/stream/channel/'+CHANNEL)
   self.assertEqual(upstream.call_args.args[1],{'profile':'pass'})
   code,state,_=self.request('/api/session/'+CHANNEL,user='admin');self.assertEqual(code,200)
   self.assertTrue(json.loads(state)['ready']);self.assertTrue(json.loads(state)['passthrough'])
 def test_recording_raw_passthrough_supports_ranges_and_rejects_bad_tokens(self):
  rec_id='f'*32
  with tempfile.TemporaryDirectory() as d,patch.object(app,'upstream') as upstream:
   item=self.item(Path(d),recording={'id':rec_id,'duration':120,'channel':CHANNEL},owner='account:admin')
   raw_url='/ts/'+CHANNEL+'/'+'d'*48+'/stream.ts'
   self.assertEqual(self.request(raw_url,headers={'Range':'bytes=1-bad'})[0],416);upstream.assert_not_called()
   upstream.return_value=_FakeUpstream(b'abcd',status=206,headers={'Content-Type':'video/mp2t','Content-Length':'4','Content-Range':'bytes 0-3/16'})
   code,body,headers=self.request(raw_url,headers={'Range':'bytes=0-3'})
   self.assertEqual(code,206);self.assertEqual(body,b'abcd');self.assertEqual(headers['Content-Range'],'bytes 0-3/16');self.assertEqual(headers['Accept-Ranges'],'bytes')
   self.assertTrue(item.passthrough);item.proc.terminate.assert_called()
   self.assertEqual(upstream.call_args.args[0],'/dvrfile/'+rec_id)
   self.assertEqual(self.request(raw_url.replace('d'*48,'e'*48))[0],404)
   self.access.config['accounts'][0]['enabled']=False;self.assertEqual(self.request(raw_url)[0],404)
 def test_vlc_session_enables_instant_passthrough_without_ffprobe_or_ffmpeg(self):
  rec_id='f'*32
  self.access.config['accounts'][0]['limits']['max_sessions']=2
  with patch.object(app,'track_info',side_effect=AssertionError('should not probe')) as probe,patch.object(app,'Playback',side_effect=AssertionError('should not spawn ffmpeg')),patch.object(app,'upstream') as upstream:
   self.assertEqual(self.request('/api/vlc-session',{'channel':CHANNEL},user='viewer')[0],403)
   code,data,_=self.request('/api/vlc-session',{'channel':CHANNEL},user='admin');self.assertEqual(code,200)
   created=json.loads(data);raw_url=created['external']['raw_url'];sid=created['id']
   probe.assert_not_called()
   self.assertEqual(self.request('/hls/'+sid+'/'+'a'*48+'/index.m3u8',user='admin')[0],404)
   upstream.return_value=_FakeUpstream(b'\x47\x00\x11\x10instant')
   code,body,_=self.request(raw_url);self.assertEqual(code,200);self.assertEqual(body,b'\x47\x00\x11\x10instant')
   code,adopted,_=self.request('/api/play',{'channel':CHANNEL,'replace':sid},user='admin');self.assertEqual(code,200)
   self.assertTrue(json.loads(adopted)['passthrough'])
   rec={'id':rec_id,'channel':CHANNEL,'channel_name':'Jade','title':'News','description':'','start':1000,'duration':120,'size':4096}
   with patch.object(app.recordings,'catalogue',return_value=[rec]):
    code,rdata,_=self.request('/api/vlc-session',{'recording':rec_id},user='admin');self.assertEqual(code,200)
    rc=json.loads(rdata)
    self.assertIn('/ts/'+rc['id']+'/',rc['external']['raw_url'])
    self.assertEqual(self.request('/api/vlc-session',{'channel':CHANNEL},user='admin')[0],429)
 def test_expiry_stop_and_unprotected_external_urls_remain_session_scoped(self):
  self.access.config['enabled']=False
  with tempfile.TemporaryDirectory() as d:
   item=self.item(Path(d),False);state=item.status();self.assertNotIn('d'*48,state['url']);url=state['external']['url'];raw=state['external']['raw_url'];self.assertIn('d'*48,url);self.assertEqual(self.request(url)[0],200);self.assertIn('/ts/',raw)
   app.SESSIONS.clear();self.assertEqual(self.request(url)[0],404);self.assertEqual(self.request(raw)[0],404)
 def test_nested_export_uses_its_selected_tvh_profile(self):
  value={'external':{'url':'/hls/'+CHANNEL+'/'+'d'*48+'/master.m3u8','raw_url':'/ts/'+CHANNEL+'/'+'d'*48+'/stream.ts'}}
  rewritten=rewrite_urls(value,'e'*32)
  self.assertEqual(rewritten['external']['url'],'/tvh/'+'e'*32+value['external']['url'])
  self.assertEqual(rewritten['external']['raw_url'],'/tvh/'+'e'*32+value['external']['raw_url'])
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
   raw='https://tv.example/tvh/'+'c'*32+'/ts/'+'a'*32+'/'+'b'*48+'/stream.ts'
   def link(value):return 'taohub-vlc://open/'+base64.urlsafe_b64encode(value.encode()).decode().rstrip('=')
   self.assertEqual(module['stream_url'](link(url)),url)
   self.assertEqual(module['stream_url'](link(raw)),raw)
   for bad in ['file:///etc/passwd',url+' --sout=bad',url+'\n',url+'?a=b',url.replace('tv.example','u:p@tv.example'),url.replace('tv.example','tv.example:0')]:
    with self.assertRaises(ValueError):module['stream_url'](link(bad))
   self.assertIn('vlc setup space ',(home/'.local/share/applications/taohub-vlc.desktop').read_text())
   r=subprocess.run(['bash',str(setup),'--uninstall'],env=env,capture_output=True,text=True,timeout=10);self.assertEqual(r.returncode,0);self.assertFalse(handler.exists())
