"""Access-control integration tests use synthetic accounts, never a real TVH."""
import base64
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import shutil
import subprocess
import ssl
import uuid
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import Mock, patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

spec=importlib.util.spec_from_file_location('secured_harbour',Path(__file__).resolve().parents[1]/'server.py')
app=importlib.util.module_from_spec(spec);spec.loader.exec_module(app)
from access import Access, DEFAULT_LIMITS, client_address, limits, password_hash, validate_preferences
CHANNEL='a'*32
PASSWORD='fixture-password-11'
HASH=password_hash(PASSWORD)


def authorization(name):
    return 'Basic '+base64.b64encode((name+':'+PASSWORD).encode()).decode()


def account(name,role='viewer',**policy):
    return dict(username=name,role=role,enabled=True,password_hash=HASH,limits={**DEFAULT_LIMITS,**policy})


class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base='http://127.0.0.1:'+str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();app.cleanup()

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.access=Access(self.temp.name)
        self.access.config.update(enabled=True,accounts=[account('admin','admin'),account('viewer',max_bitrate_kbps=2000,max_height=480,max_fps=30,max_sessions=1,codecs=['h264']),account('other')])
        self.patches=[patch.object(app,'ACCESS',self.access),patch.object(app,'channels',return_value=[{'id':CHANNEL,'name':'Fixture','number':81}]),patch.object(app,'track_info',return_value=dict(has_video=True,audio_only=False,audio_tracks=1,source_frame_rate='25',scan_known=True,interlaced=True,subtitles=[],width=1920,height=1080))]
        for p in self.patches:p.start()
        self.config=app.connection_snapshot();app.CONFIG['url']='http://fixture.test:9981'

    def tearDown(self):
        app.SESSIONS.clear();app.CONFIG.clear();app.CONFIG.update(self.config)
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup()

    def request(self,path,body=None,user=None,cookie=None,headers=None):
        h={'Content-Type':'application/json',**(headers or {})}
        if user:h['Authorization']=authorization(user)
        if cookie:h['Cookie']=cookie
        req=Request(self.base+path,None if body is None else json.dumps(body).encode(),h)
        try:
            with urlopen(req) as r:return r.status,r.read(),r.headers
        except HTTPError as e:return e.code,e.read(),e.headers

    def test_requires_login_but_manifest_login_and_offline_are_public(self):
        for path in ['/api/me','/api/channels','/api/settings','/app.js','/retro-player.js','/retro-player.css','/ghost.js','/player-layout.js','/tao-gags.js','/playback-defaults.js','/translation-ui.js']:
            code,body,headers=self.request(path)
            self.assertEqual(code,401);self.assertIn('Basic',headers['WWW-Authenticate'])
        for path in ['/','/login','/touch-gestures.js','/manifest.webmanifest','/sw.js','/offline.html','/icons/icon-192.png']:
            self.assertEqual(self.request(path)[0],200)
        self.assertIn(b'Sign in to TaoHub',self.request('/')[1])

    def test_retro_assets_are_served_to_authenticated_viewers(self):
        for path, content_type in [('/retro-player.js','javascript'),('/retro-player.css','text/css')]:
            code,body,headers=self.request(path,user='viewer')
            self.assertEqual(code,200);self.assertIn(content_type,headers['Content-Type']);self.assertTrue(body)

    def test_dvr_management_rejects_guest_viewer_invalid_scope_and_cross_origin_before_upstream(self):
        import sys
        with patch.dict(sys.modules,{app.__name__:app}),patch.object(app,'upstream') as upstream:
            self.assertEqual(self.request('/api/recordings/manage')[0],401)
            self.assertEqual(self.request('/api/recordings/manage',user='viewer')[0],403)
            self.assertEqual(self.request('/api/recordings/manage',{},user='viewer')[0],403)
            self.assertEqual(self.request('/api/recordings/manage',{},user='admin',headers={'Origin':'https://unrelated.example'})[0],403)
            self.assertEqual(self.request('/api/recordings/manage',{'scope':'stale','kind':'entry','action':'save','settings':{'enabled':False}},user='admin')[0],409)
            upstream.assert_not_called()

    def test_dvr_settings_authorization_and_revision_conflict(self):
        with patch.object(app,'DVR_SETTINGS',app.recordings.DvrSettings(self.temp.name)):
            self.assertEqual(self.request('/api/recordings/settings')[0],401)
            code,body,_=self.request('/api/recordings/settings',user='viewer')
            self.assertEqual(code,200);data=json.loads(body)
            self.assertEqual((data['can_edit'],data['settings']['instant_record_minutes']),(False,30))
            self.assertEqual(self.request('/api/recordings/settings',{'revision':0,'settings':{'instant_record_minutes':45}},user='viewer')[0],403)
            code,body,_=self.request('/api/recordings/settings',{'revision':0,'settings':{'instant_record_minutes':45}},user='admin')
            self.assertEqual(code,200);self.assertEqual(json.loads(body)['settings']['instant_record_minutes'],45)
            self.assertEqual(self.request('/api/recordings/settings',{'revision':0,'settings':{'instant_record_minutes':60}},user='admin')[0],409)

    def test_login_cookie_and_logout_work_without_persisting_basic_credentials(self):
        code,body,headers=self.request('/api/login',{},user='viewer')
        self.assertEqual(code,200)
        cookie=headers['Set-Cookie'];self.assertIn('HttpOnly',cookie);self.assertIn('SameSite=Strict',cookie)
        me=json.loads(self.request('/api/me',cookie=cookie)[1]);self.assertEqual(me['username'],'viewer')
        self.assertNotIn('password',body.decode())
        self.assertEqual(self.request('/api/logout',{},cookie=cookie)[0],200)
        self.assertEqual(self.request('/api/me',cookie=cookie)[0],401)
        self.assertEqual(self.request('/api/me',user='viewer',cookie='harbour_session=loggedout')[0],401)

    def test_failed_logins_do_not_trigger_browser_password_dialog_or_leak_account(self):
        code,body,headers=self.request('/api/login',{},headers={'Authorization':'Basic !!!'})
        self.assertEqual(code,401);self.assertIsNone(headers.get('WWW-Authenticate'))
        for _ in range(20):self.access.authenticate('Basic !!!','', '203.0.113.5',True)
        self.assertIsNone(self.access.authenticate(authorization('admin'),'','203.0.113.5',True))

    def test_cidr_bypass_is_viewer_and_spoofed_forwarded_ip_is_ignored(self):
        self.access.config['trusted_cidrs']=['192.168.3.0/24','2001:db8::/64']
        self.assertEqual(self.request('/api/me',headers={'X-Forwarded-For':'192.168.3.5'})[0],401)
        self.access.config['proxy_cidrs']=['127.0.0.1/32']
        code,body,_=self.request('/api/me',headers={'X-Forwarded-For':'192.168.3.5'})
        self.assertEqual(code,200);me=json.loads(body);self.assertEqual(me['role'],'viewer');self.assertIsNone(me['username'])
        self.assertEqual(self.request('/api/access',headers={'X-Forwarded-For':'192.168.3.5'})[0],403)
        self.assertEqual(self.access.authenticate(None,'','2001:db8::42')['role'],'viewer')
        self.assertEqual(client_address('127.0.0.1','192.168.3.5, 198.51.100.6',['127.0.0.1/32']),'198.51.100.6')
        self.assertEqual(client_address('::ffff:192.168.3.2',None,[]),'192.168.3.2')

    def test_viewer_cannot_change_server_settings_or_inspect_accounts(self):
        for path in ['/api/settings','/api/settings/test','/api/access','/api/channel-visibility']:
            self.assertEqual(self.request(path,{},user='viewer')[0],403)
        self.assertEqual(self.request('/api/access',user='viewer')[0],403)
        public=json.loads(self.request('/api/settings',user='viewer')[1]);self.assertNotIn('username',public);self.assertNotIn('has_password',public)
        public=json.loads(self.request('/api/access',user='admin')[1]);self.assertTrue(public['accounts'][0]['has_password']);self.assertNotIn('password_hash',json.dumps(public))

    def test_enable_requires_admin_and_valid_accounts_and_limits(self):
        snapshot=self.access.snapshot()
        for change in [dict(accounts=[]),dict(accounts=[{'username':'new','password':'short'}]),dict(trusted_cidrs=['invalid']),dict(accounts=[None]),dict(guest_limits={'codecs':[]})]:
            with self.assertRaises((ValueError,TypeError)):
                self.access.save({**snapshot,**change})
        self.assertIsNone(self.access.save({**snapshot,'revision':99}))
        self.assertFalse(self.access.path.exists())

    def test_save_is_atomic_private_preserves_hash_and_revokes_cookies_and_media(self):
        token=self.access.login(self.access.authenticate(authorization('admin'),'','127.0.0.1'))
        old=Mock();app.SESSIONS['c'*32]=old
        snapshot=self.access.snapshot();snapshot['accounts'][1]['limits']['max_height']=720
        code,body,_=self.request('/api/access',snapshot,user='admin')
        self.assertEqual(code,200);old.stop.assert_called_once();self.assertFalse(app.SESSIONS)
        self.assertIsNone(self.access.authenticate(None,token,'127.0.0.1'))
        self.assertEqual(self.access.path.stat().st_mode&0o777,0o600)
        restored=Access(self.temp.name);self.assertEqual(restored.config['accounts'][1]['password_hash'],HASH)
        self.assertNotIn(HASH,body.decode())

    def test_account_preferences_persist_cross_device_and_are_separate_for_each_user(self):
        body={'channel':CHANNEL,'settings':{'codec':'h265','bitrate_kbps':12000,'max_height':1080,'frame_rate':'auto','audio':0,'subtitle':None}}
        self.assertEqual(self.request('/api/preferences',body,user='other')[0],200)
        saved=json.loads(self.request('/api/preferences?channel='+CHANNEL,user='other')[1])['settings']
        self.assertEqual(saved,body['settings'])
        self.assertEqual(json.loads(self.request('/api/preferences?channel='+CHANNEL,user='viewer')[1])['settings'],{})
        restored=Access(self.temp.name);self.assertEqual(restored.preferences('other',app.visibility_scope(),CHANNEL),saved)
        self.assertEqual(restored.preferences_path.stat().st_mode&0o777,0o600)
        self.access.config['trusted_cidrs']=['127.0.0.1/32']
        self.assertEqual(self.request('/api/preferences',body)[0],403)
        self.assertEqual(json.loads(self.request('/api/preferences?channel='+CHANNEL)[1])['scope'],'device')
        self.assertEqual(self.request('/api/preferences',{'channel':CHANNEL,'settings':{'audio':True}},user='viewer')[0],400)

    def test_limits_enforced_by_play_api_and_quota_is_per_account(self):
        with patch.object(app,'Playback') as playback:
            item=playback.return_value;item.id='b'*32
            code,_,_=self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','bitrate_kbps':16000,'frame_rate':'auto','max_height':1080},user='viewer')
            self.assertEqual(code,200)
            self.assertEqual(playback.call_args.args[3],'25')
            self.assertEqual(playback.call_args.args[7],2000)
            self.assertEqual(playback.call_args.kwargs['max_height'],480)
            self.assertEqual(item.owner,'account:viewer')
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu'},user='viewer')[0],429)
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'copy'},user='viewer')[0],403)
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','codec':'h265'},user='viewer')[0],403)
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu'},user='other')[0],200)

    def test_ntsc_field_rate_cap_keeps_fractional_frames_and_unrestricted_60p(self):
        info=dict(audio_tracks=1,source_frame_rate='30000/1001',scan_known=True,interlaced=True,subtitles=[])
        with patch.object(app,'track_info',return_value=info),patch.object(app,'Playback') as playback:
            playback.return_value.id='b'*32
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu'},user='viewer')[0],200)
            self.assertEqual(playback.call_args.args[3],'30000/1001')
            app.SESSIONS.clear()
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu','compatibility':'ios'},user='other')[0],200)
            self.assertEqual(playback.call_args.args[3],'60000/1001')

    def test_native_hls_token_works_without_login_but_cannot_access_another_session(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);(folder/'index.m3u8').write_text('#EXTM3U\nseg00000001.m4s\n');(folder/'seg00000001.m4s').write_bytes(b'abcdef')
            item=Mock(folder=folder,last_seen=0,owner='account:viewer',media_token='f'*48)
            item.status.return_value={'id':CHANNEL,'ready':True};app.SESSIONS[CHANNEL]=item
            signed='/hls/'+CHANNEL+'/'+'f'*48+'/'
            self.assertEqual(self.request(signed+'index.m3u8')[0],200)
            code,data,headers=self.request(signed+'seg00000001.m4s',headers={'Range':'bytes=1-3'})
            self.assertEqual((code,data),(206,b'bcd'))
            self.assertEqual(self.request(signed.replace('f'*48,'e'*48)+'index.m3u8')[0],404)
            self.assertEqual(self.request('/hls/'+CHANNEL+'/index.m3u8')[0],401)
            self.assertEqual(self.request('/hls/'+CHANNEL+'/index.m3u8',user='other')[0],404)
            self.assertEqual(self.request('/api/session/'+CHANNEL,user='other')[0],404)
            self.assertEqual(self.request('/api/stop',{'id':CHANNEL},user='other')[0],403)
            self.assertEqual(self.request('/api/session/'+CHANNEL,user='viewer')[0],200)
            self.assertEqual(self.request('/api/stop',{'id':CHANNEL},user='viewer')[0],200)
            self.assertEqual(self.request(signed+'index.m3u8')[0],404)

    def test_account_ceiling_in_filter_and_rate_control_and_ios_keep_50_60fps(self):
        cmd=app.command(Path('/tmp/test'),'cpu',frame_rate=60,max_height=480,bitrate_kbps=2000)
        self.assertIn('min(ih,480)',cmd[cmd.index('-vf')+1]);self.assertEqual(cmd[cmd.index('-maxrate')+1],'2000k')
        for rate in [50,60,'60000/1001']:
            cmd=app.command(Path('/tmp/test'),'cpu',frame_rate=rate,compatibility='ios',max_height=1080)
            self.assertIn('min(ih,720)',cmd[cmd.index('-vf')+1]);self.assertEqual(cmd[cmd.index('-r')+1],str(rate))

    def test_manifest_and_service_worker_do_not_cache_private_pages_or_streams(self):
        manifest=json.loads(self.request('/manifest.webmanifest')[1]);self.assertEqual(manifest['display'],'standalone')
        self.assertEqual({i['sizes'] for i in manifest['icons']},{'192x192','512x512'})
        sw=self.request('/sw.js')[1].decode();self.assertIn("fetch(event.request).catch",sw)
        self.assertNotIn("'/api/",sw);self.assertNotIn("'/hls/",sw);self.assertNotIn("'/index.html'",sw)


    def test_changed_browser_account_does_not_save_preferences_to_the_wrong_account(self):
        code,body,_=self.request('/api/preferences',{'channel':CHANNEL,'settings':{'audio':0}},user='viewer',headers={'X-Harbour-Account':'other'})
        self.assertEqual(code,409);self.assertTrue(json.loads(body)['account_changed'])
        self.assertFalse(self.access.preferences_path.exists())

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg integration tools unavailable')
    def test_real_encoder_outputs_limited_resolution_and_frame_rate(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);source=folder/'source.ts'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=720x576:rate=50:duration=2','-vf','tinterlace=interleave_top','-c:v','mpeg2video','-flags','+ildct+ilme','-top','1','-f','mpegts',str(source)],check=True,timeout=15)
            cmd=app.command(folder,'cpu',frame_rate='25',bitrate_kbps=1000,max_height=360,processing={'deinterlace':'send_frame'})
            cmd[cmd.index('pipe:0')]=str(source)
            subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=30)
            output=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,avg_frame_rate,codec_name','-of','json',str(folder/'index.m3u8')]))['streams'][0]
            self.assertEqual((output['width'],output['height'],output['avg_frame_rate'],output['codec_name']),(640,360,'25/1','h264'))

    def test_parallel_starts_cannot_exceed_one_account_stream(self):
        def create(*args,**kwargs):
            return SimpleNamespace(id=uuid.uuid4().hex)
        with patch.object(app,'Playback',side_effect=create):
            with ThreadPoolExecutor(max_workers=6) as pool:
                codes=list(pool.map(lambda _:self.request('/api/play',{'channel':CHANNEL,'mode':'cpu'},user='viewer')[0],range(6)))
        self.assertEqual(codes.count(200),1)
        self.assertEqual(codes.count(429),5)
        self.assertEqual(len(app.SESSIONS),1)

    @unittest.skipUnless(shutil.which('openssl'),'OpenSSL unavailable')
    def test_builtin_https_uses_verified_tls_and_sets_secure_session_cookie(self):
        with tempfile.TemporaryDirectory() as folder:
            cert,key=Path(folder)/'cert.pem',Path(folder)/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1,DNS:localhost','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=15)
            server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
            self.assertTrue(app.configure_tls(server,str(cert),str(key)))
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                context=ssl.create_default_context(cafile=str(cert))
                request=Request('https://127.0.0.1:'+str(server.server_port)+'/api/login',b'{}',{'Authorization':authorization('viewer'),'Content-Type':'application/json'})
                with urlopen(request,context=context) as result:
                    self.assertEqual(result.status,200)
                    self.assertIn('; Secure',result.headers['Set-Cookie'])
                    self.assertEqual(json.loads(result.read())['username'],'viewer')
            finally:
                server.shutdown();server.server_close()
        with self.assertRaises(ValueError):
            app.configure_tls(None,'cert.pem',None)

    def test_https_proxy_cookie_only_trusts_configured_proxy_peers(self):
        headers={'X-Forwarded-Proto':'https'}
        cookie=self.request('/api/login',{},user='admin',headers=headers)[2]['Set-Cookie'];self.assertNotIn('; Secure',cookie)
        self.access.config['proxy_cidrs']=['127.0.0.1/32']
        cookie=self.request('/api/login',{},user='admin',headers=headers)[2]['Set-Cookie'];self.assertIn('; Secure',cookie)


if __name__=='__main__':unittest.main()
