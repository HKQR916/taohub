"""Interface typography authorization and trusted-network login regressions."""
import json
import tempfile
import unittest
from unittest.mock import patch
import test_access as fixture
from font_settings import FontSettings, DEFAULT

class FontHTTPTests(unittest.TestCase):
    setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
    request=fixture.AccessTests.request
    def setUp(self):
        fixture.AccessTests.setUp(self)
        self.fonts=FontSettings(self.temp.name)
        self.p=patch.object(fixture.app,'FONT_SETTINGS',self.fonts);self.p.start()
    def tearDown(self):
        self.p.stop();fixture.AccessTests.tearDown(self)
    def test_global_defaults_personal_override_conflicts_and_no_read_write(self):
        path='/api/interface-fonts'
        self.assertEqual(self.request(path)[0],401)
        public=json.loads(self.request(path+'/public')[1]);self.assertEqual(set(public),{'revision','defaults','enforced'})
        self.assertFalse(self.fonts.path.exists())
        self.assertEqual(self.request(path+'/defaults',{'revision':0,'settings':DEFAULT},user='viewer')[0],403)
        profile={**DEFAULT,'mode':'split','han':'wenkai','japanese':'noto-jp','latin':'noto-tc'}
        code,body,_=self.request(path+'/defaults',{'revision':0,'settings':profile},user='admin');self.assertEqual(code,200)
        self.assertEqual(json.loads(self.request(path,user='viewer')[1])['effective'],profile)
        personal={**DEFAULT,'unified':'wenkai'}
        self.assertEqual(self.request(path,{'revision':1,'settings':personal},user='viewer')[0],200)
        self.assertEqual(json.loads(self.request(path,user='viewer')[1])['effective'],personal)
        other=json.loads(self.request(path,user='other')[1]);self.assertEqual(other['effective'],profile);self.assertIsNone(other['preference']);self.assertNotIn('accounts',other)
        self.assertEqual(self.request(path+'/defaults',{'revision':1,'settings':DEFAULT},user='admin')[0],409)
        self.assertEqual(self.request(path,{'revision':2,'settings':None},user='viewer')[0],200)
        self.assertEqual(json.loads(self.request(path,user='viewer')[1])['effective'],profile)
        self.assertEqual(self.request(path,{'revision':3,'settings':{**DEFAULT,'han':'url(https://invalid.example)'}},user='viewer')[0],400)
    def test_enforcement_overrides_effective_profile_without_deleting_preferences(self):
        path='/api/interface-fonts'
        personal={**DEFAULT,'unified':'wenkai'}
        forced={**DEFAULT,'mode':'split','han':'noto-tc','japanese':'noto-jp','latin':'liberation-serif'}
        self.assertEqual(self.request(path,{'revision':0,'settings':personal},user='viewer')[0],200)
        self.assertEqual(self.request(path+'/defaults',{'revision':1,'settings':forced,'enforced':True},user='viewer')[0],403)
        self.assertEqual(self.request(path+'/defaults',{'revision':1,'settings':forced,'enforced':True},user='admin')[0],200)
        data=json.loads(self.request(path,user='viewer')[1]);self.assertEqual(data['effective'],forced);self.assertEqual(data['preference'],personal);self.assertTrue(data['enforced'])
        public=json.loads(self.request(path+'/public')[1]);self.assertTrue(public['enforced']);self.assertEqual(public['defaults'],forced)
        self.assertEqual(self.request(path+'/defaults',{'revision':2,'settings':DEFAULT,'enforced':'yes'},user='admin')[0],400)
        self.assertEqual(self.request(path+'/defaults',{'revision':2,'settings':forced,'enforced':False},user='admin')[0],200)
        self.assertEqual(json.loads(self.request(path,user='viewer')[1])['effective'],personal)
        self.assertEqual(json.loads(self.request(path,user='other')[1])['effective'],forced)

    def test_english_fonts_share_site_defaults_and_stay_latin_only(self):
        from font_settings import LATIN_CHOICES
        revision=0
        for name in ['arial','times-new-roman','liberation-sans','liberation-serif']:
            profile={**DEFAULT,'mode':'split','latin':name}
            self.assertIn(name,LATIN_CHOICES)
            self.assertEqual(self.request('/api/interface-fonts/defaults',{'revision':revision,'settings':profile},user='admin')[0],200)
            revision+=1
            for user in ['viewer','other']:
                data=json.loads(self.request('/api/interface-fonts',user=user)[1])
                self.assertEqual(data['effective']['latin'],name)
                self.assertIsNone(data['preference'])
            self.assertEqual(json.loads(self.request('/api/interface-fonts/public')[1])['defaults']['latin'],name)
            for field in ['han','japanese','unified']:
                self.assertEqual(self.request('/api/interface-fonts/defaults',{'revision':revision,'settings':{**profile,field:name}},user='admin')[0],400)

    def test_public_fonts_are_exact_allowlist_no_private_routes_or_traversal(self):
        for name in ['fonts.js','fonts.css','fonts/NotoSansTC-VF.ttf','fonts/NotoSansJP-VF.ttf','fonts/LXGWWenKai-Regular.ttf','fonts/Noto-OFL.txt','fonts/LXGW-OFL.txt','fonts/LiberationSans-Regular.ttf','fonts/LiberationSerif-Regular.ttf','fonts/Liberation-OFL.txt']:
            code,_,headers=self.request('/'+name);self.assertEqual(code,200,name)
            self.assertIn('immutable' if name.endswith('.ttf') else 'no-store',headers['Cache-Control'])
        for name in ['fonts/../access.json','fonts/interface-fonts.json','fonts/unknown.ttf']:
            self.assertEqual(self.request('/'+name)[0],401,name)
            self.assertEqual(self.request('/'+name,user='viewer')[0],404,name)
    def test_trusted_network_explicit_login_cookie_wins_over_cached_basic(self):
        self.access.config['trusted_cidrs']=['127.0.0.1/32']
        self.assertEqual(json.loads(self.request('/api/me')[1])['role'],'viewer')
        self.assertEqual(self.request('/api/interface-fonts/defaults',{'revision':0,'settings':DEFAULT})[0],403)
        for remember in [False,True]:
            code,body,headers=self.request('/api/login',{'remember':remember},user='admin')
            self.assertEqual(code,200);self.assertEqual(json.loads(body)['role'],'admin')
            cookie=headers['Set-Cookie']
            # A browser can retain HTTP Basic credentials independently of its login cookie.
            me=json.loads(self.request('/api/me',user='viewer',cookie=cookie)[1])
            self.assertEqual(me['username'],'admin');self.assertEqual(me['role'],'admin')
            self.assertEqual(self.request('/api/access',cookie=cookie,user='viewer')[0],200)
            code,body,_=self.request('/api/login',{},user='viewer',cookie=cookie)
            self.assertEqual(code,200);self.assertEqual(json.loads(body)['username'],'viewer')
            self.assertEqual(self.request('/api/logout',{},cookie=cookie)[0],200)
            self.assertIsNone(json.loads(self.request('/api/me',cookie=cookie)[1])['username'])
