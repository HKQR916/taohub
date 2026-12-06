"""No paid calls: synthetic captions, fake credentials and local provider doubles."""
from concurrent.futures import Future
from pathlib import Path
import json
import io
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, Mock
from urllib.parse import parse_qs
from urllib.error import HTTPError, URLError
from types import SimpleNamespace
import test_access as base
from test_access import app, CHANNEL
from translation import (TranslationConfig, TranslationRuntime, CaptionSession,
                         DEFAULT_TRANSLATION, signed_request, ass_event, OpenCC, aliyun_translate, ProviderError)


def configured(folder, **extra):
    config = TranslationConfig(folder)
    config.save(dict(revision=0, settings={**DEFAULT_TRANSLATION, 'provider':'aliyun',
        'access_key_id':'fixture-id', 'api_key':'fixture-secret', 'enabled':True, **extra}))
    return config


class RuntimeTests(unittest.TestCase):
    def test_appearance_save_keeps_active_service_revision_and_singleflight_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            config=configured(folder,target_language='zh-Hans')
            revision,_=config.runtime_private();provider=Mock(return_value='中文')
            runtime=TranslationRuntime(config,provider=provider)
            try:
                first=runtime.submit('日本語',revision);self.assertEqual(first.result(timeout=2),'中文')
                saved=config.snapshot(can_edit=True)
                config.save({'revision':saved['revision'],'settings':{**saved['settings'],'font':'wenkai','size':75,'background_opacity':40,'position_x':100,'position_y':80,'api_key':''}})
                self.assertEqual(config.runtime_private()[0],revision)
                self.assertIs(runtime.submit('日本語',revision),first)
                self.assertEqual(provider.call_count,1)
            finally:runtime.close()

    def test_provider_permission_errors_are_actionable_without_response_secrets(self):
        settings={'access_key_id':'fixture-id','api_key':'fixture-secret','timeout_seconds':1}
        for code, expected in [('NoPermission','alimt:TranslateGeneral'),
                               ('InvalidAccessKeyId.NotFound','Check the saved'),
                               ('fixture-secret','UnknownError'),
                               ('<script>bad</script>','UnknownError')]:
            with self.subTest(code=code), patch('translation.build_opener') as opener:
                body=json.dumps({'Code':code,'Message':'fixture-secret private provider detail',
                                 'AccessDeniedDetail':{'AuthPrincipalDisplayName':'private-user'}}).encode()
                opener.return_value.open.side_effect=HTTPError('https://example.invalid',403,'Forbidden',{},io.BytesIO(body))
                with self.assertRaises(ProviderError) as exc:aliyun_translate('字幕',settings)
                error=str(exc.exception)
                self.assertIn('HTTP 403',error);self.assertIn(expected,error)
                self.assertNotIn('fixture-secret',error);self.assertNotIn('private-user',error)
                self.assertNotIn('private provider detail',error)

    def test_provider_success_timeout_and_network_errors(self):
        settings={'access_key_id':'fixture-id','api_key':'fixture-secret','timeout_seconds':1}
        with patch('translation.build_opener') as opener:
            response=opener.return_value.open.return_value.__enter__.return_value
            response.status=200;response.read.return_value=b'{"Code":200,"Data":{"Translated":"test"}}'
            self.assertEqual(aliyun_translate('字幕',settings),'test')
        for error, expected in [(TimeoutError('fixture-secret'),'timed out'),
                                (URLError('fixture-secret'),'DNS, TLS')]:
            with patch('translation.build_opener') as opener:
                opener.return_value.open.side_effect=error
                with self.assertRaises(ProviderError) as exc:aliyun_translate('字幕',settings)
                self.assertIn(expected,str(exc.exception));self.assertNotIn('fixture-secret',str(exc.exception))

    def test_diagnostics_and_cooldown_preserve_safe_permission_error(self):
        with tempfile.TemporaryDirectory() as folder:
            config=configured(folder,target_language='zh-Hans')
            runtime=TranslationRuntime(config,provider=Mock(side_effect=ProviderError('Grant alimt:TranslateGeneral.')))
            try:
                with self.assertRaises(ProviderError):runtime.submit('字幕',1).result(2)
                for _ in range(100):
                    if runtime.diagnostics()['last_error']:break
                    time.sleep(.01)
                self.assertIn('alimt:TranslateGeneral',runtime.diagnostics()['last_error'])
                with self.assertRaisesRegex(ProviderError,'alimt:TranslateGeneral'):runtime.submit('次の字幕',1)
                runtime.cooldown=0;runtime.provider=Mock(return_value='中文')
                self.assertEqual(runtime.submit('次の字幕',1).result(2),'中文')
                for _ in range(100):
                    if runtime.diagnostics()['completed']:break
                    time.sleep(.01)
                self.assertIsNone(runtime.diagnostics()['last_error'])
                self.assertIsInstance(runtime.diagnostics()['last_latency_ms'],int)
                self.assertEqual(runtime.diagnostics()['completed'],1)
            finally:runtime.close()

    def test_credentials_redacted_migration_and_clear(self):
        with tempfile.TemporaryDirectory() as folder:
            config = configured(folder)
            for admin in (True, False):
                view = json.dumps(config.snapshot(admin))
                self.assertNotIn('fixture-id', view); self.assertNotIn('fixture-secret', view)
            self.assertTrue(config.snapshot(True)['has_access_key_id'])
            config.save(dict(revision=1, settings={**DEFAULT_TRANSLATION,'provider':'aliyun','access_key_id':'','api_key':''}))
            self.assertEqual(config.private()[1]['access_key_id'], 'fixture-id')
            config.save(dict(revision=2, settings={**DEFAULT_TRANSLATION,'clear_credentials':True}))
            self.assertFalse(config.snapshot(True)['has_access_key_id'])
            self.assertNotIn('fixture-secret', config.path.read_text())

    def test_signed_post_uses_fixed_https_body_and_no_secret_in_request(self):
        request = signed_request('こんにちは & +', 'fixture-id', 'fixture-secret', '2026-10-25T00:00:00Z', 'nonce')
        self.assertEqual(request.full_url, 'https://mt.cn-hangzhou.aliyuncs.com/')
        body = parse_qs(request.data.decode())
        self.assertEqual(body['SourceText'], ['こんにちは & +']); self.assertEqual(body['TargetLanguage'], ['zh'])
        headers = dict((k.lower(),v) for k,v in request.header_items())
        self.assertEqual(headers['x-acs-action'], 'TranslateGeneral')
        # Frozen reference produced independently by official tea-openapi 0.4.3.
        vector=signed_request('日本語 & +','fixture-id','fixture-secret','2026-10-25T00:00:00Z','fixed-nonce')
        self.assertTrue(vector.get_header('Authorization').endswith('Signature=b65f064c16a1debee5c1418ee66b53f48d8d6b1724912aa9a64348c0dc1f5ff1'))
        self.assertIn('ACS3-HMAC-SHA256 Credential=fixture-id,', headers['authorization'])
        self.assertNotIn('fixture-secret', str(headers)); self.assertNotIn('Secret', request.data.decode())
        self.assertNotEqual(headers['authorization'], signed_request('other','fixture-id','fixture-secret','2026-10-25T00:00:00Z','nonce').get_header('Authorization'))

    @unittest.skipUnless(OpenCC, 'Install requirements.txt')
    def test_shared_singleflight_real_opencc_and_persistent_cap(self):
        with tempfile.TemporaryDirectory() as folder:
            config = configured(folder, monthly_limit=6)
            gate=threading.Event(); calls=[]
            def provider(text, settings):
                calls.append(text); gate.wait(2); return '电视节目'
            runtime=TranslationRuntime(config, provider)
            try:
                a=runtime.submit('日本語',1); b=runtime.submit('日本語',1)
                self.assertIs(a,b); gate.set()
                self.assertEqual(a.result(3),'電視節目')
                self.assertEqual(calls,['日本語']); self.assertEqual(runtime.usage()['characters'],3)
                runtime.submit('次字幕',1).result(3)
                with self.assertRaisesRegex(RuntimeError,'limit'):runtime.submit('新',1)
                other=TranslationRuntime(config, provider)
                try:self.assertEqual(other.usage()['characters'],6)
                finally:other.close()
                self.assertEqual(runtime.path.stat().st_mode&0o777,0o600)
            finally:gate.set();runtime.close()

    def test_failed_request_not_retried_and_error_never_exposes_provider_body(self):
        with tempfile.TemporaryDirectory() as folder:
            config=configured(folder,target_language='zh-Hans')
            runtime=TranslationRuntime(config, provider=Mock(side_effect=RuntimeError('fixture-failure')))
            try:
                with self.assertRaises(RuntimeError):runtime.submit('字幕',1).result(2)
                # Callback cooldown prevents a retry storm on the next new line.
                for _ in range(30):
                    if runtime.cooldown:break
                    time.sleep(.01)
                with self.assertRaises(RuntimeError):runtime.submit('別字幕',1)
                self.assertEqual(runtime.provider.call_count,1)
            finally:runtime.close()
        with patch('translation.build_opener') as opener:
            opener.return_value.open.side_effect=ValueError('fixture-secret untrusted provider response')
            with self.assertRaises(RuntimeError) as exc:aliyun_translate('x',{'access_key_id':'id','api_key':'fixture-secret','timeout_seconds':1})
            self.assertNotIn('fixture-secret',str(exc.exception))

    def test_clear_finite_duration_and_late_translation_do_not_extend_caption(self):
        with tempfile.TemporaryDirectory() as folder:
            future=Future(); runtime=Mock();runtime.submit.return_value=future
            session=CaptionSession(Path(folder)/'captions.ass',runtime,1,{'layout':'ja-zh','target_language':'zh-Hant'})
            try:
                first=ass_event('Dialogue: 0,0:00:01.00,9:59:59.99,Default,,0,0,0,,{\\pos(80,240)}日本語\\N字幕')
                self.assertEqual(first['japanese'],'日本語\n字幕'); self.assertEqual(first['end'],16)
                session.accept(first)
                session.accept(ass_event('Dialogue: 0,0:00:03.00,9:59:59.99,Default,,0,0,0,,'))
                future.set_result('中文')
                snapshot=session.snapshot();self.assertEqual(snapshot['events'][0]['end'],3)
                self.assertEqual(snapshot['events'][0]['chinese'],'中文')
                self.assertEqual(snapshot['events'][1]['japanese'],'');runtime.submit.assert_called_once()
            finally:session.close()

    def test_translation_command_preserves_gpu_and_writes_text_same_input(self):
        args=app.command(Path('/tmp'),'vaapi',subtitle=0,canvas=(1920,1080),subtitle_codec='arib_caption',deinterlacer='vaapi_bob',translation=(1,{}))
        self.assertEqual(args.count('-i'),1)
        self.assertIn('ass',args);self.assertIn('/tmp/captions.ass',args)
        self.assertNotIn('-filter_complex',args)
        self.assertIn('deinterlace_vaapi=mode=bob',args[args.index('-vf')+1])
        self.assertEqual(args[-5:],['-flush_packets','1','-f','ass','/tmp/captions.ass'])


class CaptionHTTPTests(unittest.TestCase):
    setUpClass=classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(base.AccessTests.tearDownClass.__func__)
    setUp=base.AccessTests.setUp
    tearDown=base.AccessTests.tearDown
    request=base.AccessTests.request

    def test_caption_endpoint_enforces_owner_and_current_channel_access(self):
        item=SimpleNamespace(owner='user:viewer',channel=CHANNEL,closed=False,captions=Mock())
        # Use the actual principal owner format, not an assumed account identifier.
        principal=self.access.authenticate(base.authorization('viewer'),'', '127.0.0.1')
        item.owner=principal['owner'];app.SESSIONS[CHANNEL]=item
        item.captions.snapshot.return_value={'events':[{'japanese':'日本語','chinese':'中文'}]}
        self.assertEqual(self.request('/api/captions/'+CHANNEL)[0],401)
        self.assertEqual(self.request('/api/captions/'+CHANNEL,user='other')[0],404)
        self.assertEqual(self.request('/api/captions/'+CHANNEL,user='viewer')[0],200)
        self.assertEqual(self.request('/api/captions/'+CHANNEL,user='admin')[0],200)
        self.access.config['accounts'][1]['channel_access']={'mode':'selected','scope':app.visibility_scope(),'channels':[],'tags':[],'excluded':[]}
        self.assertEqual(self.request('/api/captions/'+CHANNEL,user='viewer')[0],404)

if __name__=='__main__':unittest.main()
