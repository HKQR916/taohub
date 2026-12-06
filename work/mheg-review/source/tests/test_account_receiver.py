"""Synthetic account persistence, revocation and receiver trust boundaries."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import receiver_storage as storage
import test_access as fixture
from access import Access
from tv_settings import RECEIVER_DEFAULTS

class RememberTests(unittest.TestCase):
    def test_saved_signin_survives_restart_but_not_logout_password_change_or_expiry(self):
        with tempfile.TemporaryDirectory() as d:
            a=Access(d);a.config.update(enabled=True,accounts=[fixture.account('viewer')]);Path(a.path).write_text(json.dumps(a.config))
            principal=a.authenticate(fixture.authorization('viewer'),'','127.0.0.1',True)
            token=a.login(principal,True);self.assertNotIn(token,a.remembered_path.read_text())
            b=Access(d);self.assertEqual(b.authenticate(None,token,'127.0.0.1')['username'],'viewer')
            b.config['accounts'][0]['password_hash']='changed';self.assertIsNone(b.authenticate(None,token,'127.0.0.1'))
            b=Access(d);b.logout(token);self.assertIsNone(Access(d).authenticate(None,token,'127.0.0.1'))
            short=a.login(principal);self.assertIsNone(Access(d).authenticate(None,short,'127.0.0.1'))
            token=a.login(principal,True)
            with patch('access.time.time',return_value=10**12):self.assertIsNone(a.authenticate(None,token,'127.0.0.1'))
    def test_location_cells_account_service_isolation_merge_and_bounds(self):
        with tempfile.TemporaryDirectory() as d:
            initial=storage.profile(d,'one',RECEIVER_DEFAULTS);self.assertFalse((Path(d)/'receiver-accounts.json').exists())
            saved=storage.profile(d,'one',RECEIVER_DEFAULTS,dict(revision=0,settings=dict(zipcode='0010001',prefecture=14,regioncode=0)))
            self.assertEqual(saved['settings']['regioncode'],2732)
            self.assertIsNone(storage.profile(d,'one',RECEIVER_DEFAULTS,dict(revision=0,settings=saved['settings'])))
            self.assertEqual(storage.profile(d,'two',RECEIVER_DEFAULTS)['settings']['zipcode'],'')
            storage.cells(d,'one','s1',{'nvram_prefix=local&block=1':'AAA='})
            storage.cells(d,'one','s1',{'nvram_prefix=local&block=2':'BBB='})
            self.assertEqual(len(storage.cells(d,'one','s1')['values']),2)
            self.assertEqual(storage.cells(d,'two','s1')['values'],{})
            self.assertEqual(storage.cells(d,'one','s2')['values'],{})
            for changes in [{'app-secret':'x'},{'nvram_prefix=receiverinfo%2Fzipcode':'x'},{'nvram_prefix=local':'x'*8193}]:
                with self.assertRaises(ValueError):storage.cells(d,'one','s1',changes)
            self.assertEqual(len(storage.cells(d,'one','s1')['values']),2)

class AccountHTTPTests(unittest.TestCase):
    setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
    setUp=fixture.AccessTests.setUp
    tearDown=fixture.AccessTests.tearDown
    request=fixture.AccessTests.request
    def test_cookie_flag_and_profile_scope(self):
        code,_,h=self.request('/api/login',{'remember':True},user='viewer');self.assertEqual(code,200);self.assertIn('Max-Age=2592000',h['Set-Cookie'])
        self.assertEqual(self.request('/api/login',{'remember':'yes'},user='viewer')[0],400)
        self.assertEqual(self.request('/api/receiver-profile')[0],401)
        body=dict(revision=0,settings=dict(zipcode='0010001',prefecture=14,regioncode=0))
        self.assertEqual(self.request('/api/receiver-profile',body,user='viewer')[0],200)
        self.assertEqual(json.loads(self.request('/api/receiver-profile',user='other')[1])['revision'],0)
    def test_second_instance_uses_its_own_saved_cookie(self):
        with patch.object(fixture.app,'COOKIE_NAME','harbour_session_8788'):
            code,_,headers=self.request('/api/login',{'remember':True},user='viewer')
            cookie=headers['Set-Cookie'];self.assertTrue(cookie.startswith('harbour_session_8788_http='))
            self.assertEqual(self.request('/api/me',cookie=cookie)[0],200)
        self.assertEqual(self.request('/api/me',cookie=cookie)[0],401)
    def test_storage_requires_current_owner_channel_and_generation(self):
        app=fixture.app
        item=SimpleNamespace(owner='account:viewer',channel=fixture.CHANNEL,datacast=SimpleNamespace(generation=3,decoder=None))
        app.SESSIONS['fixture']=item
        body=dict(id='fixture',generation=3,action='save',changes={'nvram_prefix=local&block=1':'AAA='})
        self.assertEqual(self.request('/api/data-storage',body,user='viewer')[0],200)
        self.assertEqual(self.request('/api/data-storage',body,user='other')[0],404)
        self.assertEqual(self.request('/api/data-storage',body,user='admin')[0],404)
        self.assertEqual(self.request('/api/data-storage',{**body,'generation':2},user='viewer')[0],404)
        self.assertEqual(self.request('/api/data-storage',body)[0],401)
        body['action']='load'
        self.assertEqual(json.loads(self.request('/api/data-storage',body,user='viewer')[1])['values']['nvram_prefix=local&block=1'],'AAA=')
        with patch.object(app.Handler,'playback_allowed',return_value=False):
            self.assertEqual(self.request('/api/data-storage',body,user='viewer')[0],404)
