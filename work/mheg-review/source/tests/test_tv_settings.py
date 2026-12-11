import base64
import copy
import json
from pathlib import Path
import socket
import os
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch,Mock
import atsc
import bml_network
import hls_captions
from tv_settings import TVSettings,CC_DEFAULTS,RECEIVER_DEFAULTS,validate
import test_access as fixture
app,CHANNEL=fixture.app,fixture.CHANNEL


class TVSettingsTests(unittest.TestCase):
    def test_fake_ip_dns_uses_public_resolution_and_revalidates_every_address(self):
        def row(ip):return (socket.AF_INET,socket.SOCK_STREAM,6,'',(ip,80))
        fake=[row('198.18.5.145')];public=[row('93.184.216.34')]
        with patch.object(socket,'getaddrinfo',return_value=fake),patch.object(bml_network,'public_dns',return_value=public) as resolve:
            self.assertEqual(bml_network.addresses('beacon.example.jp',80),public)
            resolve.assert_called_once_with('beacon.example.jp',80)
        with patch.object(socket,'getaddrinfo',return_value=fake),patch.object(bml_network,'public_dns',return_value=[row('127.0.0.1')]):
            with self.assertRaises(ValueError):bml_network.addresses('beacon.example.jp',80)
        for rows in [public,[row('127.0.0.1')],[row('198.18.5.145'),row('127.0.0.1')]]:
            with patch.object(socket,'getaddrinfo',return_value=rows),patch.object(bml_network,'public_dns') as resolve:
                if rows==public:self.assertEqual(bml_network.addresses('beacon.example.jp',80),public)
                else:
                    with self.assertRaises(ValueError):bml_network.addresses('beacon.example.jp',80)
                resolve.assert_not_called()
        with patch.object(socket,'create_connection') as connect:
            for host in ['198.18.5.145','127.0.0.1','receiver.local','host.lan','internal','user@host.example']:
                with self.assertRaises(ValueError):bml_network.public_dns(host,80)
            connect.assert_not_called()

    def test_https_dns_is_pinned_authenticated_bounded_and_has_no_credentials(self):
        reply=Mock(status=200);reply.getheader.return_value='identity'
        reply.read.return_value=json.dumps({'Status':0,'Answer':[{'type':1,'data':'93.184.216.34'}]}).encode()
        conn=Mock();conn.getresponse.return_value=reply;sock=Mock();context=Mock()
        with patch.object(bml_network.http.client,'HTTPConnection',return_value=conn),patch.object(socket,'create_connection',return_value=sock) as connect,patch.object(bml_network.ssl,'create_default_context',return_value=context):
            rows=bml_network.public_dns('beacon.example.jp',80)
        self.assertEqual(rows[0][4],('93.184.216.34',80));connect.assert_called_once_with(('1.1.1.1',443),timeout=2)
        context.wrap_socket.assert_called_once_with(sock,server_hostname='cloudflare-dns.com')
        method,url=conn.request.call_args.args;self.assertEqual(method,'GET');self.assertEqual(url,'/dns-query?name=beacon.example.jp&type=A')
        self.assertFalse(set(k.lower() for k in conn.request.call_args.kwargs['headers'])&{'cookie','authorization','referer'})
        reply.read.assert_called_once_with(16385);conn.close.assert_called_once();sock.close.assert_called_once()
        for status,body in [(302,b'{}'),(200,b'x'*16385),(200,b'{}'),(200,b'{"Status":0,"Answer":[{"type":1,"data":"invalid"}]}')]:
            reply.status=status;reply.read.return_value=body
            with patch.object(bml_network.http.client,'HTTPConnection',return_value=conn),patch.object(socket,'create_connection',return_value=sock),patch.object(bml_network.ssl,'create_default_context',return_value=context):
                with self.assertRaises(ValueError):bml_network.public_dns('beacon.example.jp',80)

    def test_public_connection_check_is_pinned_bounded_and_sends_no_application_data(self):
        policy={**RECEIVER_DEFAULTS,'network':True,'always_allow':True}
        sock=Mock();row=(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',80))
        with patch.object(bml_network,'addresses',return_value=[row]),patch.object(socket,'socket',return_value=sock):
            result=bml_network.check('http://d.tv-asahi.co.jp/','',policy,lambda:True,3000)
        self.assertTrue(result['success']);self.assertEqual(result['ipAddress'],'93.184.216.34')
        sock.connect.assert_called_once_with(('93.184.216.34',80));sock.send.assert_not_called();sock.close.assert_called_once()
        self.assertGreater(sock.settimeout.call_args.args[0],0);self.assertLessEqual(sock.settimeout.call_args.args[0],3)
        with patch.object(bml_network,'addresses') as dns:
            for url,body,timeout in [('https://d.tv-asahi.co.jp/','',3000),('http://d.tv-asahi.co.jp/x','',3000),('http://d.tv-asahi.co.jp/?x','',3000),('http://d.tv-asahi.co.jp/','secret',3000),('http://d.tv-asahi.co.jp/','',True),('http://d.tv-asahi.co.jp/','',5001)]:
                with self.assertRaises(ValueError):bml_network.check(url,body,policy,lambda:True,timeout)
            dns.assert_not_called()

    def test_connection_check_rejects_private_addresses_and_revoked_playback(self):
        policy={**RECEIVER_DEFAULTS,'network':True,'always_allow':True}
        with patch.object(bml_network,'addresses') as dns:
            with self.assertRaises(PermissionError):bml_network.check('http://d.tv-asahi.co.jp/','',policy,lambda:False)
            dns.assert_not_called()
        row=(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',80))
        with patch.object(bml_network,'addresses',return_value=[row]),patch.object(socket,'socket') as create:
            with self.assertRaises(PermissionError):bml_network.check('http://d.tv-asahi.co.jp/','',policy,Mock(side_effect=[True,False]))
            create.assert_not_called()
        sock=Mock();sock.connect.side_effect=TimeoutError()
        with patch.object(bml_network,'addresses',return_value=[row]),patch.object(socket,'socket',return_value=sock):
            self.assertFalse(bml_network.check('http://d.tv-asahi.co.jp/','',policy,lambda:True)['success'])
            sock.close.assert_called_once()
        with patch.object(socket,'getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',80))]),patch.object(socket,'socket') as create:
            with self.assertRaises(ValueError):bml_network.check('http://d.tv-asahi.co.jp/','',policy,lambda:True)
            create.assert_not_called()

    def beacon_exchange(self, url='http://beacon.nhk.jp/', method='POST', body=b'Denbun=',
                        status=470, response_body=b'1', always=True):
        policy={**RECEIVER_DEFAULTS,'network':True,'always_allow':always,
                'read_origins':['http://beacon.nhk.jp'],'submit_origins':['http://beacon.nhk.jp']}
        response=Mock(status=status);response.getheader.side_effect=lambda key,default=None:default
        response.read1.side_effect=[response_body,b'']
        connection=Mock();connection.getresponse.return_value=response;sock=Mock()
        with patch.object(bml_network,'addresses',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',80))]),patch.object(socket,'socket',return_value=sock),patch.object(bml_network.http.client,'HTTPConnection',return_value=connection):
            result=bml_network.fetch(url,method,base64.b64encode(body).decode() if method=='POST' else '',policy,lambda:True)
        return result,connection

    def test_nhk_empty_beacon_compatibility_retains_actual_status_and_body(self):
        result,connection=self.beacon_exchange()
        self.assertEqual(result['status'],200)
        self.assertEqual(result['upstream_status'],470)
        self.assertEqual(result['compatibility'],'nhk-empty-beacon')
        self.assertEqual(base64.b64decode(result['body']),b'1')
        self.assertEqual(connection.request.call_args.kwargs['body'],b'Denbun=')
        headers=connection.request.call_args.kwargs['headers']
        self.assertFalse(set(map(str.lower,headers)) & {'cookie','authorization','referer','proxy-authorization'})

    def test_nhk_compatibility_never_marks_real_submissions_or_other_errors_successful(self):
        cases=[dict(body=b'Denbun=vote%3D1'),dict(body=b'Denbun=&receiver=123'),
               dict(url='http://beacon.nhk.jp/vote'),dict(url='http://beacon.nhk.jp/?action=vote'),
               dict(url='http://other.example.jp/'),dict(url='http://beacon.nhk.jp.other.example.jp/'),
               dict(method='GET'),dict(always=False),dict(status=403),dict(status=500),
               dict(response_body=b'0'),dict(response_body=b'<html>Denied</html>')]
        for case in cases:
            with self.subTest(**case):
                result,_=self.beacon_exchange(**case)
                self.assertEqual(result['status'],case.get('status',470))
                self.assertNotIn('compatibility',result)
                self.assertNotIn('upstream_status',result)

    def test_legacy_receiver_adds_default_without_writing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'receiver-settings.json'
            legacy={k:v for k,v in RECEIVER_DEFAULTS.items() if k!='always_allow'}
            path.write_text(json.dumps(dict(revision=7,settings=legacy)))
            before=path.read_bytes();settings=TVSettings(folder,'receiver')
            self.assertFalse(settings.snapshot()['settings']['always_allow'])
            self.assertEqual(path.read_bytes(),before)
            self.assertFalse(validate('receiver',legacy)['always_allow'])
            with self.assertRaises(ValueError):validate('receiver',{**RECEIVER_DEFAULTS,'always_allow':1})

    def test_always_allow_public_http_and_https_without_lists(self):
        policy={**RECEIVER_DEFAULTS,'network':True,'always_allow':True}
        for url in ['http://beacon.example.jp/','https://data.example.jp/news']:
            for method in ['GET','POST']:self.assertTrue(bml_network.target(url,policy,method))
        with self.assertRaises(ValueError):bml_network.target('http://beacon.example.jp/',{**policy,'network':False},'POST')
        for url in ['file:///etc/passwd','https://user@data.example.jp/','http://data.example.jp:8080/']:
            with self.assertRaises(ValueError):bml_network.target(url,policy,'POST')
        with patch.object(socket,'getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('127.0.0.1',80))]):
            with self.assertRaises(ValueError):bml_network.addresses('beacon.example.jp',80)

    @unittest.skipUnless(os.getenv('ATSC_TEST_ENGINE'),'Set ATSC_TEST_ENGINE to the patched CCExtractor for actual positions')
    def test_actual_608_top_colour_and_708_relative_anchor(self):
        from atsc_fixture import make_fixture
        for kind,position,selection in [('608','top',['-1']),('708','center',['--service','1'])]:
            with tempfile.TemporaryDirectory() as folder:
                source=make_fixture(os.getenv('FIXTURE_FFMPEG','ffmpeg'),folder,kind,position)
                with source.open('rb') as file:
                    result=subprocess.run([os.environ['ATSC_TEST_ENGINE'],'--stdin','--stdout','-in=ts','-out=srt','--no-bom','--no-progress-bar']+selection,
                        stdin=file,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env={**os.environ,'TAOHUB_CC_JSON':'1'},timeout=15,check=False)
                # Upstream 708 summary can return NO_CAPTIONS (10) despite valid stdout.
                self.assertIn(result.returncode,(0,10))
                events=[e for line in result.stdout.splitlines() if (e:=atsc.screen_event(line))]
                self.assertEqual(len(events),1)
                self.assertIn('TAOHUB CC'+kind,events[0]['original'])
                self.assertAlmostEqual(events[0]['end'],4.037,delta=.15)
                row=events[0]['screen'][0]
                if kind=='608':
                    self.assertEqual(row['y'],5);self.assertEqual(row['color'],'#00ff00')
                else:
                    self.assertGreater(row['x'],50);self.assertLess(row['x'],60)
                    self.assertGreater(row['y'],45);self.assertLess(row['y'],50)

    def test_atomic_revisions_validation_and_unset_receiver(self):
        with tempfile.TemporaryDirectory() as folder:
            config=TVSettings(folder,'receiver')
            self.assertEqual(config.snapshot()['settings'],RECEIVER_DEFAULTS)
            self.assertEqual(list(Path(folder).iterdir()),[])
            saved=config.save(dict(revision=0,settings={**RECEIVER_DEFAULTS,'zipcode':'0123456','prefecture':14}))
            self.assertEqual(saved['settings']['regioncode'],0xaac)
            self.assertEqual(TVSettings(folder,'receiver').snapshot()['settings']['zipcode'],'0123456')
            self.assertIsNone(config.save(dict(revision=0,settings=RECEIVER_DEFAULTS)))
            for key,value in [('network',1),('prefecture',True),('zipcode','123'),('read_origins',['https://*.example.jp']),('submit_origins',['http://data.example.jp'])]:
                with self.assertRaises(ValueError):validate('receiver',{**RECEIVER_DEFAULTS,key:value})
            for key,value in [('size',101),('opacity',True),('font','url(secret)'),('foreground','<script>')]:
                with self.assertRaises(ValueError):validate('cc',{**CC_DEFAULTS,key:value})

    def test_real_grid_positions_style_and_bad_protocol(self):
        raw=dict(tao_cc=1,start=1000,end=4000,rows=15,cols=32,cells=[[0,2,'A','00ff00',1,0],[0,3,'<','00ff00',1,0],[13,20,'B','ffffff',0,1]])
        event=atsc.screen_event(json.dumps(raw))
        self.assertEqual(event['original'],'A<\nB')
        self.assertEqual(len(event['screen']),2)
        self.assertEqual(event['screen'][0]['x'],10.625)
        self.assertEqual(event['screen'][0]['y'],5)
        self.assertEqual(event['screen'][1]['y'],83)
        for cells in ([],[[99,0,'A','ffffff',0,0]],[[0,0,'<script>','ffffff',0,0]],raw['cells'][::-1]):
            self.assertIsNone(atsc.screen_event(json.dumps({**raw,'cells':cells})))
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);(folder/'index.m3u8').write_text('#EXTM3U\n#EXTINF:2,\nseg00000000.m4s\n')
            event.update(id=1,chinese='中文')
            item=SimpleNamespace(folder=folder,captions=Mock())
            item.captions.snapshot.return_value=dict(source_language='en',events=[event],translated=False)
            vtt=hls_captions.media(item,'captions.vtt').decode()
            self.assertIn('position:10.625%,line-left',vtt)
            self.assertIn('line:5.0%',vtt)
            self.assertIn('A&lt;',vtt)
            self.assertIn('line:75% align:center',vtt) # Legacy supplied translation remains bounded above the original.
            self.assertIn('rgba(0,0,0,1.0)',vtt)
            bottom=hls_captions.media(item,'captions.vtt',{**CC_DEFAULTS,'position':'bottom','background':'transparent'}).decode()
            self.assertNotIn('line-left',bottom)
            self.assertIn('background-color:transparent',bottom)

    def test_network_origin_dns_rebinding_and_no_upstream_on_revocation(self):
        policy={**RECEIVER_DEFAULTS,'network':True,'read_origins':['https://data.example.jp'],'submit_origins':['https://data.example.jp']}
        for url in ('http://data.example.jp/x','https://data.example.jp.evil.test/','https://user@data.example.jp/','https://data.example.jp:444/','file:///etc/passwd','https://data.example.jp/#x'):
            with self.assertRaises(ValueError):bml_network.target(url,policy,'GET')
        for ip in ('127.0.0.1','10.1.1.1','169.254.169.254','100.100.233.1','::1','::ffff:8.8.8.8',
                   '2002:0a00:0001::','64:ff9b::a00:1','::a00:1','224.0.0.1'):
            with patch.object(socket,'getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',(ip,443))]):
                with self.assertRaises(ValueError):bml_network.addresses('data.example.jp',443)
        with patch.object(bml_network,'addresses') as dns:
            with self.assertRaises(PermissionError):bml_network.fetch('https://data.example.jp/','GET','',policy,lambda:False)
            dns.assert_not_called()
        with self.assertRaises(ValueError):bml_network.fetch('https://data.example.jp/','POST',base64.b64encode(b'x'*4097).decode(),policy,lambda:True)

    def test_pinned_transport_has_no_redirect_cookie_or_app_headers(self):
        policy={**RECEIVER_DEFAULTS,'network':True,'read_origins':['https://data.example.jp'],'submit_origins':['https://data.example.jp']}
        response=Mock(status=200);response.getheader.side_effect=lambda key,default=None:default
        response.read1.side_effect=[b'result',b'']
        connection=Mock();connection.getresponse.return_value=response
        sock=Mock();tls=Mock();tls.wrap_socket.return_value=sock
        with patch.object(bml_network,'addresses',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',('93.184.216.34',443))]),patch.object(socket,'socket',return_value=sock),patch.object(bml_network.ssl,'create_default_context',return_value=tls),patch.object(bml_network.http.client,'HTTPConnection',return_value=connection):
            result=bml_network.fetch('https://data.example.jp/vote','POST',base64.b64encode(b'Denbun=test').decode(),policy,lambda:True)
            sock.connect.assert_called_once_with(('93.184.216.34',443))
            tls.wrap_socket.assert_called_once_with(sock,server_hostname='data.example.jp')
            self.assertEqual(base64.b64decode(result['body']),b'result')
            headers=connection.request.call_args.kwargs['headers']
            self.assertFalse(set(map(str.lower,headers)) & {'cookie','authorization','referer','proxy-authorization'})
            response.status=302
            with self.assertRaises(ValueError):bml_network.fetch('https://data.example.jp/','GET','',policy,lambda:True)
            response.status=200;response.read1.side_effect=[b'x'*(bml_network.MAX_RESPONSE+1)]
            with self.assertRaises(ValueError):bml_network.fetch('https://data.example.jp/','GET','',policy,lambda:True)


class TVSettingsHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.AccessTests.setUpClass.__func__(cls)
    @classmethod
    def tearDownClass(cls):fixture.AccessTests.tearDownClass.__func__(cls)
    request=fixture.AccessTests.request
    def setUp(self):
        fixture.AccessTests.setUp(self)
        self.cc=TVSettings(self.temp.name,'cc');self.receiver=TVSettings(self.temp.name,'receiver')
        for p in (patch.object(app,'CC_SETTINGS',self.cc),patch.object(app,'RECEIVER_SETTINGS',self.receiver)):
            p.start();self.patches.append(p)
    tearDown=fixture.AccessTests.tearDown

    def test_connection_check_requires_current_owner_and_keeps_network_policy(self):
        self.receiver.save(dict(revision=0,settings={**RECEIVER_DEFAULTS,'network':True,'always_allow':True}))
        session='3'*32;app.SESSIONS[session]=SimpleNamespace(owner='account:viewer',channel=CHANNEL,datacast=SimpleNamespace(generation=1,decoder=object()))
        body=dict(id=session,generation=1,url='http://d.tv-asahi.co.jp/',method='CHECK',body='',timeout_ms=3000)
        with patch.object(app.bml_network,'check',return_value=dict(success=True,ipAddress='93.184.216.34',responseTimeMillis=12)) as probe,patch.object(app.bml_network,'fetch') as fetch:
            self.assertEqual(self.request('/api/data-network',body)[0],401)
            self.assertEqual(self.request('/api/data-network',body,'other')[0],404)
            self.assertEqual(self.request('/api/data-network',{**body,'generation':2},'viewer')[0],404)
            probe.assert_not_called()
            code,raw,_=self.request('/api/data-network',body,'viewer');self.assertEqual(code,200);self.assertTrue(json.loads(raw)['connection']['success'])
            self.assertEqual(probe.call_args.args[-1],3000);self.assertTrue(probe.call_args.args[3]())
            self.receiver.save(dict(revision=1,settings=RECEIVER_DEFAULTS))
            self.assertFalse(probe.call_args.args[3]())
            self.assertEqual(self.request('/api/data-network',body,'viewer')[0],400)
            self.assertEqual(probe.call_count,1);fetch.assert_not_called()

    def test_admin_only_shared_settings_and_conflicts(self):
        for path,settings in [('/api/cc-settings',CC_DEFAULTS),('/api/receiver-settings',RECEIVER_DEFAULTS)]:
            self.assertEqual(self.request(path)[0],401)
            self.assertEqual(self.request(path,dict(revision=0,settings=settings),'viewer')[0],403)
            self.assertEqual(self.request(path,dict(revision=0,settings=settings),'admin')[0],200)
            self.assertEqual(json.loads(self.request(path,user='viewer')[1])['revision'],1)
            self.assertEqual(self.request(path,dict(revision=0,settings=settings),'admin')[0],409)

    def test_network_owner_acl_consent_replay_and_no_calls_for_denials(self):
        self.receiver.save(dict(revision=0,settings={**RECEIVER_DEFAULTS,'network':True,'read_origins':['https://data.example.jp'],'submit_origins':['https://data.example.jp']}))
        session='1'*32
        item=SimpleNamespace(owner='account:viewer',channel=CHANNEL,datacast=SimpleNamespace(generation=1,decoder=object()))
        app.SESSIONS[session]=item
        body=dict(id=session,generation=1,url='https://data.example.jp/vote',method='POST',body=base64.b64encode(b'Denbun=test').decode())
        with patch.object(app.bml_network,'fetch',return_value=dict(status=200,body='',headers={})) as upstream:
            self.assertEqual(self.request('/api/data-network',body)[0],401)
            self.assertEqual(self.request('/api/data-network',body,'other')[0],404)
            self.assertEqual(self.request('/api/data-network',{**body,'generation':2},'viewer')[0],404)
            self.assertEqual(self.request('/api/data-network',body,'viewer')[0],400)
            self.assertEqual(self.request('/api/data-network',{**body,'url':'https://other.example.jp/'},'viewer')[0],400)
            upstream.assert_not_called()
            token=json.loads(self.request('/api/data-network/approve',body,'viewer')[1])['consent']
            self.assertEqual(self.request('/api/data-network',{**body,'consent':token},'viewer')[0],200)
            self.assertEqual(upstream.call_count,1)
            self.assertEqual(self.request('/api/data-network',{**body,'consent':token},'viewer')[0],400)
            self.access.config['accounts'][1]['enabled']=False
            self.assertEqual(self.request('/api/data-network',{**body,'method':'GET','body':''},'admin')[0],404)
            self.assertEqual(upstream.call_count,1)

    def test_always_allow_persists_bypasses_prompts_and_respects_revocation(self):
        policy={**RECEIVER_DEFAULTS,'network':True,'always_allow':True}
        self.assertEqual(self.request('/api/receiver-settings',dict(revision=0,settings=policy),'viewer')[0],403)
        self.assertEqual(self.request('/api/receiver-settings',dict(revision=0,settings=policy),'admin')[0],200)
        self.assertTrue(TVSettings(self.temp.name,'receiver').snapshot()['settings']['always_allow'])
        session='2'*32
        item=SimpleNamespace(owner='account:viewer',channel=CHANNEL,datacast=SimpleNamespace(generation=1,decoder=object()))
        app.SESSIONS[session]=item
        body=dict(id=session,generation=1,url='http://beacon.example.jp/',method='POST',body=base64.b64encode(b'Denbun=').decode())
        with patch.object(app.bml_network,'fetch',return_value=dict(status=200,body='',headers={})) as upstream:
            for user,status in [(None,401),('other',404),('viewer',200),('viewer',200)]:
                self.assertEqual(self.request('/api/data-network',body,user)[0],status)
            self.assertEqual(upstream.call_count,2)
            self.assertEqual(self.request('/api/data-network',{**body,'generation':2},'viewer')[0],404)
            def revoke(*args):
                self.receiver.save(dict(revision=1,settings={**policy,'network':False}))
                self.assertFalse(args[-1]())
                return dict(status=200,body='',headers={})
            upstream.side_effect=revoke
            self.assertEqual(self.request('/api/data-network',body,'viewer')[0],404)
            self.assertEqual(self.request('/api/data-network',body,'viewer')[0],400)
            self.assertEqual(upstream.call_count,3)
