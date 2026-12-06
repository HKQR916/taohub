"""Browser Cookie header regressions, with synthetic sessions and no real upstream."""
import json
import unittest
from unittest.mock import patch
import test_access as fixture

class CookieIsolationTests(unittest.TestCase):
    setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
    setUp=fixture.AccessTests.setUp
    tearDown=fixture.AccessTests.tearDown
    request=fixture.AccessTests.request

    def test_foreign_json_cookie_before_login_cookie_does_not_turn_admin_into_guest(self):
        self.access.config['trusted_cidrs']=['127.0.0.1/32']
        _,_,headers=self.request('/api/login',{},user='admin')
        cookie=headers['Set-Cookie'].split(';',1)[0]
        dirty='otherapp={"theme":"dark"}; '+cookie
        code,body,_=self.request('/api/me',cookie=dirty)
        self.assertEqual(code,200)
        self.assertEqual(json.loads(body)['username'],'admin')
        self.assertEqual(self.request('/api/access',cookie=dirty)[0],200)

    def test_legacy_cookie_migrates_and_logout_cannot_fall_back_to_it(self):
        self.access.config['trusted_cidrs']=['127.0.0.1/32']
        _,_,headers=self.request('/api/login',{'remember':True},user='admin')
        value=headers['Set-Cookie'].split(';',1)[0].split('=',1)[1]
        legacy=fixture.app.LEGACY_COOKIE_NAME+'='+value
        self.assertEqual(json.loads(self.request('/api/me',cookie=legacy)[1])['username'],'admin')
        _,_,out=self.request('/api/logout',{},cookie=legacy)
        loggedout=out['Set-Cookie'].split(';',1)[0]
        self.assertIsNone(json.loads(self.request('/api/me',cookie=loggedout+'; '+legacy)[1])['username'])
        self.assertIsNone(json.loads(self.request('/api/me',cookie=legacy)[1])['username'])

    def test_transport_names_differ_and_untrusted_forwarded_proto_is_ignored(self):
        name=self.request('/api/login',{},user='admin')[2]['Set-Cookie'].split('=',1)[0]
        self.assertTrue(name.endswith('_http'))
        self.assertEqual(self.request('/api/login',{},user='admin',headers={'X-Forwarded-Proto':'https'})[2]['Set-Cookie'].split('=',1)[0],name)
        self.access.config['proxy_cidrs']=['127.0.0.1/32']
        secure=self.request('/api/login',{},user='admin',headers={'X-Forwarded-Proto':'https'})[2]['Set-Cookie']
        self.assertTrue(secure.split('=',1)[0].endswith('_https'))
        self.assertIn('; Secure',secure)
        self.assertNotEqual(secure.split('=',1)[0],name)

    def test_target_cookie_parser_is_bounded_exact_and_rejects_conflicting_values(self):
        from access import session_cookie_value
        a,b='a'*64,'b'*64
        self.assertEqual(session_cookie_value('bad={"x":1}; target='+a,'target'),a)
        self.assertIsNone(session_cookie_value('target2='+a,'target'))
        self.assertEqual(session_cookie_value('target='+a+'; target='+b,'target'),'')
        self.assertEqual(session_cookie_value('target='+a+'; target='+a,'target'),a)
        self.assertEqual(session_cookie_value('target=invalid','target'),'')
        self.assertEqual(session_cookie_value('target="'+a+'"','target'),a)
        self.assertEqual(session_cookie_value('x'*65537,'target'),'')
