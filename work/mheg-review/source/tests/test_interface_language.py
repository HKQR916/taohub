"""Language policy, legacy settings and authenticated scope; no real upstream."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import test_access as base
from test_access import app, PASSWORD
from access import Access


class LanguageTests(unittest.TestCase):
    def test_legacy_defaults_read_without_rewriting_private_config(self):
        with tempfile.TemporaryDirectory() as d:
            a=Access(d)
            a.path.write_text(json.dumps(a.config))
            before=a.path.read_bytes()
            self.assertEqual(a.interface_language()['effective'],'en')
            self.assertEqual(a.path.read_bytes(),before)

    def test_policy_persistence_new_accounts_and_personal_overrides(self):
        with tempfile.TemporaryDirectory() as d:
            a=Access(d)
            saved=a.interface_language(body=dict(revision=0,global_default='zh-Hant',new_user_default='ja',all_users='default'),policy=True)
            self.assertEqual(saved['effective'],'zh-Hant')
            body=a.snapshot();body['accounts']=[dict(username='new',password=PASSWORD,enabled=True,role='viewer')]
            a.save(body)
            self.assertEqual(a.interface_language('new')['effective'],'ja')
            a.interface_language('new',dict(language='en'))
            self.assertEqual(Access(d).interface_language('new')['effective'],'en')
            # Old access clients must preserve the newer policy and personal choice.
            old=a.snapshot();old.pop('interface_language')
            old['accounts'][0].pop('interface_language')
            a.save(old)
            self.assertEqual(a.interface_language('new')['effective'],'en')
            self.assertEqual(a.interface_language()['new_user_default'],'ja')
            # Changing new-user default does not rewrite existing users.
            a.interface_language(body=dict(revision=1,global_default='zh-Hant',new_user_default='en',all_users='default'),policy=True)
            self.assertEqual(a.interface_language('new')['effective'],'en')
            body=a.snapshot();body['accounts'].append(dict(username='next',password=PASSWORD,role='viewer',enabled=True));a.save(body)
            self.assertEqual(a.interface_language('next')['effective'],'en')

    def test_forced_language_and_release_restore_saved_choices(self):
        with tempfile.TemporaryDirectory() as d:
            a=Access(d);body=a.snapshot();body['accounts']=[dict(username='user',password=PASSWORD,role='viewer')];a.save(body)
            a.interface_language('user',dict(language='zh-Hant'))
            a.interface_language(body=dict(revision=0,global_default='en',new_user_default='default',all_users='ja'),policy=True)
            self.assertEqual(a.interface_language('user')['effective'],'ja')
            self.assertEqual(a.interface_language()['effective'],'ja')
            with self.assertRaises(ValueError):a.interface_language('user',dict(language='en'))
            a.interface_language(body=dict(revision=1,global_default='en',new_user_default='default',all_users='default'),policy=True)
            self.assertEqual(a.interface_language('user')['effective'],'zh-Hant')

    def test_bad_languages_revisions_and_untrusted_fields_never_write(self):
        with tempfile.TemporaryDirectory() as d:
            a=Access(d);before=copy.deepcopy(a.config)
            for key,value in [('global_default','default'),('global_default','<script>'),('new_user_default',[]),('all_users',True),('revision',True)]:
                with self.subTest(key=key),self.assertRaises(ValueError):
                    a.interface_language(body={**dict(revision=0,global_default='en',new_user_default='default',all_users='default'),key:value},policy=True)
            self.assertIsNone(a.interface_language(body=dict(revision=4,global_default='ja',new_user_default='ja',all_users='ja'),policy=True))
            self.assertEqual(a.config,before);self.assertFalse(a.path.exists())


class LanguageHTTPTests(unittest.TestCase):
    setUpClass=classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(base.AccessTests.tearDownClass.__func__)
    setUp=base.AccessTests.setUp
    tearDown=base.AccessTests.tearDown
    request=base.AccessTests.request

    def test_public_assets_and_policy_do_not_expose_accounts_or_private_state(self):
        with patch.object(app,'upstream') as upstream:
            for path in ['/locales.js','/i18n.js','/api/interface-language/public']:
                self.assertEqual(self.request(path)[0],200)
            public=json.loads(self.request('/api/interface-language/public')[1])
            self.assertEqual(set(public),{'revision','global_default','all_users'})
            upstream.assert_not_called()
        self.assertEqual(self.request('/api/interface-language')[0],401)

    def test_viewers_only_edit_own_language_and_sessions_survive_policy_saves(self):
        policy=dict(revision=0,global_default='zh-Hant',new_user_default='ja',all_users='default')
        self.assertEqual(self.request('/api/interface-language/policy',policy,user='viewer')[0],403)
        self.assertEqual(self.request('/api/interface-language',dict(language='ja',username='other'),user='viewer')[0],400)
        self.assertEqual(self.request('/api/interface-language',dict(language='ja'),user='viewer')[0],200)
        self.assertEqual(self.access.interface_language('other')['effective'],'en')
        _,_,headers=self.request('/api/login',{},user='viewer');cookie=headers['Set-Cookie']
        revision=self.access.config['revision'];limits=copy.deepcopy(self.access.config['accounts'][1]['limits'])
        with patch.object(app,'upstream') as upstream:
            self.assertEqual(self.request('/api/interface-language/policy',policy,user='admin')[0],200)
            self.assertEqual(self.request('/api/me',cookie=cookie)[0],200)
            upstream.assert_not_called()
        self.assertEqual(self.access.config['revision'],revision)
        self.assertEqual(self.access.config['accounts'][1]['limits'],limits)
        self.assertEqual(self.request('/api/interface-language/policy',policy,user='admin')[0],409)
        me=json.loads(self.request('/api/interface-language',cookie=cookie)[1])
        self.assertEqual(me['effective'],'ja');self.assertFalse(me['can_edit'])

    def test_login_and_index_bootstrap_use_correct_language_without_content_translation(self):
        self.access.interface_language('viewer',dict(language='ja'))
        page=self.request('/',user='viewer')[1].decode()
        self.assertIn('<html lang="ja"',page);self.assertIn('data-language-preference="ja"',page)
        self.assertIn('Thou art the Light of the World',page)
        self.access.interface_language(body=dict(revision=0,global_default='zh-Hant',new_user_default='default',all_users='default'),policy=True)
        self.assertIn(b'<html lang="zh-Hant"',self.request('/login')[1])
        self.assertIn(b'data-language-account="0"',self.request('/login')[1])


if __name__=='__main__':unittest.main()
