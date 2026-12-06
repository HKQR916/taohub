"""Native relay policy and transport tests. Synthetic fixtures; no real TVH."""
import json
import io,subprocess,tempfile,shutil,time
from pathlib import Path
from unittest.mock import Mock,patch
import unittest
import native_decode as nd
import test_access as base
from access import DEFAULT_LIMITS,default_channel_access
from arib_fixture import crc_mpeg,caption_packet

app=base.app

def section(table,body):
    length=len(body)+4;value=bytes([table,0xb0|(length>>8),length&255])+body
    return value+crc_mpeg(value)
def packet(pid,section):
    data=b'\0'+section
    return bytes([0x47,0x40|(pid>>8),pid&255,0x10])+data.ljust(184,b'\xff')
def transport(programs=1):
    pat=section(0,b'\0\1\xc1\0\0'+b''.join((i+1).to_bytes(2,'big')+bytes([0xf0,i]) for i in range(programs)))
    pmt=section(2,bytes.fromhex('0001 c10000 e100 f000 02e100f000 0fe102f000 06e101f008 520130 fd03000800'))
    audio=bytearray(caption_packet(2,b'\x0c',0));audio[1]=0x41;audio[2]=2
    return packet(0,pat)+packet(4096,pmt)+bytes(audio)

class TransportTests(unittest.TestCase):
    def test_policy_requires_explicit_full_admin_and_feature(self):
        principal=dict(username='fixture',role='admin',limits=DEFAULT_LIMITS)
        self.assertTrue(nd.eligible(principal,True));self.assertFalse(nd.eligible(principal,False))
        for field,value in [('username',None),('role','viewer')]:self.assertFalse(nd.eligible({**principal,field:value},True))
        for field,value in [('max_bitrate_kbps',8000),('max_height',1080),('max_fps',30),('codecs',['h264'])]:
            self.assertFalse(nd.eligible({**principal,'limits':{**DEFAULT_LIMITS,field:value}},True))
    def test_chunk_boundaries_and_header_clock(self):
        inspector=nd.Inspector();data=transport()
        for at in range(0,len(data),17):inspector.feed(data[at:at+17])
        m=inspector.metadata();self.assertEqual(m['codec'],'mpeg2video');self.assertEqual(m['video_pid'],256)
        self.assertEqual(m['audio_pid'],258);self.assertEqual(m['first_audio_pts'],180000);self.assertEqual(m['data_pids'],[257])
    def test_sequence_header_changes_cannot_exceed_source_policy(self):
        inspector=nd.Inspector();inspector.feed(transport())
        def sequence(width,height,rate):
            payload=b'\0\0\1\xb3'+bytes([width>>4,((width&15)<<4)|(height>>8),height&255,0x30|rate])
            return bytes([0x47,0x01,0x00,0x10])+payload.ljust(184,b'\xff')
        inspector.feed(sequence(1920,1080,4))
        for width,height,rate in [(1920,1080,7),(4096,2161,4)]:
            with self.assertRaises(ValueError):inspector.feed(sequence(width,height,rate))
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'Synthetic media tools unavailable')
    def test_real_synthetic_header_probe_and_single_fixed_source(self):
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'fixture.ts'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=30000/1001','-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','2','-c:v','mpeg2video','-c:a','aac','-f','mpegts',str(target)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            data=target.read_bytes();item=nd.RawSession(base.CHANNEL,'account:fixture',1,{},Mock(),shutil.which('ffprobe'))
            item.inspector.feed(data);item.verify_headers(data)
            self.assertFalse(item.closed);self.assertEqual(item.output['codec'],'mpeg2video');self.assertEqual(item.output['frame_rate'],'30000/1001');self.assertEqual(item.output['width'],320)
            item.stop()
    def test_full_mux_forbidden(self):
        with self.assertRaisesRegex(ValueError,'single-service'):nd.Inspector().feed(transport(2))
    def test_crc_corruption_does_not_authorize_a_stream(self):
        value=bytearray(transport());value[14]^=1;i=nd.Inspector();i.feed(value);self.assertIsNone(i.metadata())
    def test_scrambled_or_unaligned_transport_rejected(self):
        for offset in (0,3):
            value=bytearray(transport());value[offset]=0 if offset==0 else value[offset]|0xc0
            with self.assertRaises(ValueError):nd.Inspector().feed(value)
    def test_ring_reader_bound_and_single_claim(self):
        item=nd.RawSession('a'*32,'account:test',0,{},Mock(),'unused');item.output={};item.output={'codec':'mpeg2video'}
        item.blocks.append((0,b'abcdef'));item.end=6
        self.assertTrue(item.claim());self.assertFalse(item.claim());self.assertEqual(item.read(1,3)[0],b'bcd')
        item.start=4
        with self.assertRaises(ValueError):item.read(0)
        item.stop();self.assertTrue(item.closed)
    def test_deadline_closes_and_notifies_only_once(self):
        item=nd.RawSession('a'*32,'account:test',0,{},Mock(),'unused');done=Mock();item.on_close=done
        item.expire();item.stop();done.assert_called_once_with(item);self.assertIn('120-second',item.error)

class NativeHTTP(unittest.TestCase):
    setUpClass=classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(base.AccessTests.tearDownClass.__func__)
    request=base.AccessTests.request
    def setUp(self):
        base.AccessTests.setUp(self)
        self.flags=patch.object(app,'NATIVE_TEST_ENABLED',True);self.flags.start()
        self.diagnostic=patch.object(app,'NATIVE_TEST_ADMIN_DIAGNOSTIC',False);self.diagnostic.start()
        self.begin=patch.object(nd.RawSession,'begin');self.begin_mock=self.begin.start()
        self.upstream=patch.object(app,'upstream');self.upstream_mock=self.upstream.start()
    def tearDown(self):
        for item in list(app.SESSIONS.values()):item.stop()
        self.upstream.stop();self.begin.stop();self.flags.stop();self.diagnostic.stop();base.AccessTests.tearDown(self)
    def create(self):
        code,raw,_=self.request('/api/native-decode',{'channel':base.CHANNEL},user='admin')
        self.assertEqual(code,200,raw);return app.SESSIONS[json.loads(raw)['id']]
    def test_not_logged_in_and_nonadmin_rejected_before_source(self):
        self.assertEqual(self.request('/api/native-decode',{'channel':base.CHANNEL})[0],401)
        self.assertEqual(self.request('/api/native-decode',{'channel':base.CHANNEL},user='viewer')[0],403)
        self.begin_mock.assert_not_called();self.upstream_mock.assert_not_called()
    def test_disabled_and_limited_admin_rejected(self):
        app.NATIVE_TEST_ENABLED=False
        self.assertEqual(self.request('/api/native-decode',{'channel':base.CHANNEL},user='admin')[0],403)
        app.NATIVE_TEST_ENABLED=True;self.access.config['accounts'][0]['limits']['max_bitrate_kbps']=8000
        self.assertEqual(self.request('/api/native-decode',{'channel':base.CHANNEL},user='admin')[0],403)
        self.begin_mock.assert_not_called()
    def test_authorized_diagnostic_allows_admin_without_mutating_normal_limits(self):
        policy=self.access.config['accounts'][0]['limits'];policy.update(max_bitrate_kbps=6000,max_height=1080)
        before=json.dumps(self.access.config,sort_keys=True)
        app.NATIVE_TEST_ADMIN_DIAGNOSTIC=True
        item=self.create();self.assertEqual(item.owner,'account:admin')
        self.assertEqual(json.dumps(self.access.config,sort_keys=True),before)
        self.assertEqual(self.request('/api/native-decode',{'channel':base.CHANNEL},user='viewer')[0],403)
        self.assertEqual(self.request('/api/play',{'channel':base.CHANNEL,'mode':'copy'},user='admin')[0],403)
        app.NATIVE_TEST_ENABLED=False
        self.assertEqual(self.request('/api/native-decode',{'channel':base.CHANNEL},user='admin')[0],403)
    def test_body_cannot_supply_url_mux_or_other_fields(self):
        for body in [{'channel':base.CHANNEL,'url':'http://private.example/'},{'channel':'invalid'}, {'channel':[]}, {'service':1}]:
            self.assertEqual(self.request('/api/native-decode',body,user='admin')[0],400)
        self.begin_mock.assert_not_called()
    def test_channel_acl_before_start(self):
        self.access.config['accounts'][0]['channel_access']={**default_channel_access(),'mode':'selected','scope':app.visibility_scope()}
        self.assertEqual(self.request('/api/native-decode',{'channel':base.CHANNEL},user='admin')[0],403)
        self.begin_mock.assert_not_called()
    def test_session_limits_and_fixed_source(self):
        item=self.create();self.assertEqual(item.channel,base.CHANNEL);self.assertEqual(item.owner,'account:admin')
        app.MAX_SESSIONS,old=1,app.MAX_SESSIONS
        try:self.assertEqual(self.request('/api/native-decode',{'channel':base.CHANNEL},user='admin')[0],429)
        finally:app.MAX_SESSIONS=old
    def test_other_admin_cannot_read_or_stop_and_revocation_blocks(self):
        item=self.create();self.access.config['accounts'].append(base.account('second','admin'))
        self.assertEqual(self.request('/api/session/'+item.id,user='second')[0],404)
        self.assertEqual(self.request('/api/native-decode/'+item.id+'/stream',user='second')[0],404)
        self.assertEqual(self.request('/api/stop',{'id':item.id},user='second')[0],403)
        self.access.config['revision']+=1
        self.assertEqual(self.request('/api/session/'+item.id,user='admin')[0],404)
        self.assertEqual(self.request('/api/native-decode/'+item.id+'/stream',user='admin')[0],404)
    def test_stream_auth_and_no_url_parameters(self):
        item=self.create();item.output={'codec':'mpeg2video'}
        self.assertEqual(self.request('/api/native-decode/'+item.id+'/stream')[0],401)
        self.assertEqual(self.request('/api/native-decode/'+item.id+'/stream?url=bad',user='admin')[0],404)
        self.assertEqual(self.request('/api/native-decode/'+item.id+'/stream',user='admin',headers={'Range':'bytes=0-'})[0],416)
    def test_stream_closes_session_and_releases_slot(self):
        item=self.create();item.output={'codec':'mpeg2video'};item.read=Mock(return_value=(b'fixture',True))
        code,data,headers=self.request('/api/native-decode/'+item.id+'/stream',user='admin')
        self.assertEqual(code,200);self.assertEqual(data,b'fixture');self.assertEqual(headers['Cache-Control'],'no-store')
        self.assertNotIn(item.id,app.SESSIONS);self.assertTrue(item.closed)
    def test_revocation_while_waiting_does_not_send_buffered_raw_bytes(self):
        item=self.create();item.output={'codec':'mpeg2video'}
        def revoke(*_):
            self.access.config['revision']+=1
            return b'must-not-be-sent',False
        item.read=Mock(side_effect=revoke)
        code,data,_=self.request('/api/native-decode/'+item.id+'/stream',user='admin')
        self.assertEqual(code,200);self.assertEqual(data,b'');self.assertNotIn(item.id,app.SESSIONS)
    def test_deadline_releases_slot(self):
        item=self.create();item.expire();self.assertNotIn(item.id,app.SESSIONS)
    def test_no_legacy_receiver_or_sleep_timer_for_raw_session(self):
        item=self.create()
        self.assertEqual(self.request('/api/data-broadcast',{'id':item.id,'action':'start'},user='admin')[0],400)
        self.assertEqual(self.request('/api/sleep-timer',{'id':item.id,'seconds':20},user='admin')[0],400)
