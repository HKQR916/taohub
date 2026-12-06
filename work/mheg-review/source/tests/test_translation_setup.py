"""Draft translation settings: no provider calls, secret redaction and shared preferences."""
import json
import tempfile
import unittest
from unittest.mock import patch
import test_access as base
from test_access import app, CHANNEL
from translation import DEFAULT_TRANSLATION, TranslationConfig, validate_translation
from access import validate_preferences


class TranslationSettingsTests(unittest.TestCase):
    def test_presentation_is_validated_public_and_legacy_clients_preserve_it(self):
        with tempfile.TemporaryDirectory() as folder:
            config=TranslationConfig(folder)
            before=config.path.exists();data=config.snapshot();self.assertEqual(data['settings']['font'],'noto-tc');self.assertEqual(data['settings']['size'],100);self.assertFalse(before);self.assertFalse(config.path.exists())
            saved=config.save({'revision':0,'settings':{**DEFAULT_TRANSLATION,'font':'wenkai','size':75}})
            self.assertEqual(config.snapshot()['settings']['font'],'wenkai')
            saved=config.save({'revision':saved['revision'],'settings':dict(DEFAULT_TRANSLATION)})
            self.assertEqual(saved['settings']['font'],'wenkai');self.assertEqual(saved['settings']['size'],75)
            for key,value in [('font','url(https://evil.example/)'),('font',[]),('size',True),('size',999),('position_x',True),('position_y',81),('background_opacity',101)]:
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):validate_translation({**DEFAULT_TRANSLATION,key:value})
            self.assertIsNone(config.save({'revision':0,'settings':DEFAULT_TRANSLATION}))

    def test_draft_save_keeps_secret_private_and_never_connects(self):
        with tempfile.TemporaryDirectory() as folder, patch('socket.create_connection') as connect:
            store = TranslationConfig(folder)
            result = store.save(dict(revision=0, settings={**DEFAULT_TRANSLATION,
                                'provider': 'chat_api', 'endpoint': 'https://example.invalid/translate',
                                'model': 'fixture-model', 'api_key': 'fixture-key-translation'}))
            self.assertFalse(result['active']); self.assertFalse(result['runtime_available'])
            self.assertEqual(result['status'], 'setup_only'); self.assertTrue(result['has_api_key'])
            self.assertNotIn('fixture-key-translation', json.dumps(result)); connect.assert_not_called()
            self.assertEqual(store.path.stat().st_mode & 0o777, 0o600)
            other = TranslationConfig(folder)
            self.assertEqual(other.snapshot(True), result)
            public = other.snapshot(False)
            self.assertNotIn('endpoint', public['settings']); self.assertNotIn('model', public['settings'])
            self.assertNotIn('fixture-key-translation', json.dumps(public))
            self.assertEqual(store.save(dict(revision=0, settings=DEFAULT_TRANSLATION)), None)
            self.assertEqual(other.snapshot(True), result)

    def test_blank_retains_key_clear_removes_and_invalid_input_does_not_write(self):
        with tempfile.TemporaryDirectory() as folder:
            store = TranslationConfig(folder)
            store.save(dict(revision=0, settings={**DEFAULT_TRANSLATION, 'api_key': 'fixture-secret'}))
            kept = store.save(dict(revision=1, settings={**DEFAULT_TRANSLATION, 'api_key': ''}))
            self.assertTrue(kept['has_api_key'])
            before = store.path.read_bytes()
            with self.assertRaises(ValueError):
                store.save(dict(revision=2, settings={**DEFAULT_TRANSLATION, 'api_key': 'new', 'clear_api_key': True}))
            self.assertEqual(store.path.read_bytes(), before)
            cleared = store.save(dict(revision=2, settings={**DEFAULT_TRANSLATION, 'clear_api_key': True}))
            self.assertFalse(cleared['has_api_key']); self.assertNotIn('fixture-secret', store.path.read_text())

    def test_validation_allows_unconfigured_setup_and_rejects_bad_urls_or_values(self):
        self.assertEqual(validate_translation(DEFAULT_TRANSLATION)['provider'], 'later')
        for key, value in [('endpoint', 'file:///etc/passwd'), ('endpoint', 'https://user:pass@example.invalid'),
                           ('endpoint', 'https://example.invalid/?key=secret'), ('endpoint', 'https://example.invalid/#secret'),
                           ('endpoint', 'http://example.invalid:bad'), ('endpoint', 'http://example.invalid:0'),
                           ('endpoint', 'https://example.invalid/a b'), ('model', 'x\ny'),
                           ('api_key', True), ('api_key', 'key\nvalue'), ('api_key', 'x'*2049),
                           ('provider', 'unknown'), ('layout', 'other'), ('target_language', 'ja'), ('default_mode', True)]:
            with self.subTest(key=key, value=str(value)[:20]), self.assertRaises(ValueError):
                validate_translation({**DEFAULT_TRANSLATION, key: value})
        for value in (None, [], {}, {**DEFAULT_TRANSLATION, 'active': True}):
            with self.assertRaises(ValueError): validate_translation(value)
        self.assertEqual(validate_translation({**DEFAULT_TRANSLATION, 'endpoint': 'http://[::1]:8080/translate'})['endpoint'], 'http://[::1]:8080/translate')


class TranslationHTTPTests(unittest.TestCase):
    setUpClass = classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass = classmethod(base.AccessTests.tearDownClass.__func__)
    request = base.AccessTests.request

    def setUp(self):
        base.AccessTests.setUp(self)
        self.translation = TranslationConfig(self.temp.name)
        self.translation_patch = patch.object(app, 'TRANSLATION', self.translation)
        self.translation_patch.start()

    def tearDown(self):
        self.translation_patch.stop()
        base.AccessTests.tearDown(self)

    def test_qwen_admin_setup_redaction_and_bad_endpoint(self):
        payload={'revision':0,'settings':{**DEFAULT_TRANSLATION,'provider':'qwen_mt','api_key':'sk-http-fixture','enabled':True,'target_language':'zh-Hans'}}
        with patch('translation.build_opener') as opener,patch('translation.OpenCC'):
            self.assertEqual(self.request('/api/subtitle-translation',payload,user='viewer')[0],403)
            code,raw,_=self.request('/api/subtitle-translation',payload,user='admin');self.assertEqual(code,200,raw);self.assertTrue(json.loads(raw)['active']);self.assertNotIn('sk-http-fixture',raw.decode())
            code,raw,_=self.request('/api/subtitle-translation',user='viewer');self.assertEqual(code,200);self.assertNotIn('endpoint',json.loads(raw)['settings']);self.assertNotIn('sk-http-fixture',raw.decode())
            before=self.translation.path.read_bytes()
            for endpoint in ('https://evil.example',['malformed']):
                self.assertEqual(self.request('/api/subtitle-translation',{'revision':1,'settings':{**payload['settings'],'endpoint':endpoint}},user='admin')[0],400)
            self.assertEqual(self.translation.path.read_bytes(),before);opener.assert_not_called()

    def test_admin_saves_viewers_read_shared_public_setup_and_guests_cannot_write(self):
        payload = dict(revision=0, settings={**DEFAULT_TRANSLATION, 'provider': 'local',
                       'endpoint': 'http://fixture.invalid:8080', 'model': 'fixture-model',
                       'layout': 'zh-ja', 'target_language': 'zh-Hans', 'api_key': 'fixture-api-secret'})
        self.assertEqual(self.request('/api/subtitle-translation')[0], 401)
        for user in ('viewer', 'other'):
            self.assertEqual(self.request('/api/subtitle-translation', payload, user=user)[0], 403)
        code, body, _ = self.request('/api/subtitle-translation', payload, user='admin')
        self.assertEqual(code, 200); self.assertNotIn(b'fixture-api-secret', body)
        self.assertFalse(json.loads(body)['active'])
        for user in ('viewer', 'other'):
            data = json.loads(self.request('/api/subtitle-translation', user=user)[1])
            self.assertEqual(data['scope'], 'server'); self.assertFalse(data['can_edit'])
            self.assertEqual(data['settings']['layout'], 'zh-ja')
            self.assertEqual(data['settings']['target_language'], 'zh-Hans')
            self.assertNotIn('endpoint', data['settings']); self.assertNotIn('api_key', data['settings'])
        self.access.config['trusted_cidrs'] = ['127.0.0.1/32']
        self.assertEqual(self.request('/api/subtitle-translation')[0], 200)
        self.assertEqual(self.request('/api/subtitle-translation', payload)[0], 403)
        self.assertEqual(self.request('/api/subtitle-translation', payload, user='admin')[0], 409)
        self.assertEqual(self.request('/api/subtitle-translation', dict(revision=1, settings={}), user='admin')[0], 400)

    def test_open_admin_mode_can_save_without_named_account(self):
        self.access.config['enabled'] = False
        self.assertEqual(self.request('/api/subtitle-translation', dict(revision=0, settings=DEFAULT_TRANSLATION))[0], 200)
        self.assertEqual(json.loads(self.request('/api/subtitle-translation')[1])['status'], 'setup_only')

    def test_channel_translation_intent_is_saved_as_an_override_only(self):
        for choice in ('default', 'off', 'bilingual'):
            settings = dict(subtitle_translation=choice)
            self.assertEqual(validate_preferences(settings), settings)
            payload = dict(channel=CHANNEL, settings=settings)
            self.assertEqual(self.request('/api/preferences', payload, user='viewer')[0], 200)
            saved = json.loads(self.request('/api/preferences?channel='+CHANNEL, user='viewer')[1])['settings']
            self.assertEqual(saved, settings)
        self.assertEqual(self.request('/api/preferences', dict(channel=CHANNEL, settings={'subtitle_translation': 'active'}), user='viewer')[0], 400)
        self.assertFalse(json.loads(self.request('/api/subtitle-translation', user='viewer')[1])['active'])

if __name__ == '__main__': unittest.main()
