"""Dedicated Serve listener and host setup use synthetic tailnet data only."""
import importlib.util,json,os,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
import test_access as fixture
from test_access import app

class HttpsTests(unittest.TestCase):
 setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
 tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
 setUp=fixture.AccessTests.setUp
 tearDown=fixture.AccessTests.tearDown
 request=fixture.AccessTests.request
 origin='https://tv.tail123.ts.net:8443'
 def headers(self,**changes):return {'Host':'tv.tail123.ts.net:8443','X-Forwarded-Host':'tv.tail123.ts.net:8443','X-Forwarded-Proto':'https','X-Forwarded-For':'100.80.1.2',**changes}
 def test_dedicated_listener_preserves_identity_cookie_and_guest_boundaries(self):
  self.server.tailscale_origin=self.origin
  try:
   self.access.config['trusted_cidrs']=['127.0.0.1/32','192.168.3.0/24']
   with patch.object(app,'upstream') as upstream:
    self.assertEqual(self.request('/api/me',headers=self.headers())[0],401)
    for changes in [{'X-Forwarded-For':'192.168.3.4'},{'X-Forwarded-For':'100.80.1.2, 127.0.0.1'},{'X-Forwarded-For':''},{'X-Forwarded-Host':'wrong.test'},{'Host':'wrong.test'},{'X-Forwarded-Proto':'http'},{'Tailscale-Funnel-Request':'?1'}]:
     self.assertEqual(self.request('/api/channels',headers=self.headers(**changes))[0],403)
    upstream.assert_not_called()
   code,data,headers=self.request('/api/login',{},user='admin',headers=self.headers());self.assertEqual(code,200)
   cookie=headers['Set-Cookie'];self.assertIn('_https=',cookie);self.assertIn('; Secure',cookie)
   self.assertEqual(json.loads(self.request('/api/me',cookie=cookie,headers=self.headers())[1])['role'],'admin')
   self.access.config['accounts'][0]['enabled']=False
   self.assertEqual(self.request('/api/me',cookie=cookie,headers=self.headers())[0],401)
   self.access.config['trusted_cidrs']=['100.80.1.2/32']
   guest=json.loads(self.request('/api/me',headers=self.headers())[1]);self.assertEqual(guest['role'],'viewer');self.assertIsNone(guest['username'])
  finally:del self.server.tailscale_origin
 def test_direct_http_does_not_trust_tailscale_headers(self):
  self.access.config['trusted_cidrs']=['100.80.1.2/32']
  self.assertEqual(self.request('/api/me',headers=self.headers())[0],401)
  cookie=self.request('/api/login',{},user='viewer',headers=self.headers())[2]['Set-Cookie'];self.assertIn('_http=',cookie);self.assertNotIn('; Secure',cookie)
 def test_origin_public_discovery_and_validation(self):
  with patch.dict(os.environ,{'TAOHUB_TAILSCALE_HTTPS_URL':self.origin}):
   self.assertEqual(json.loads(self.request('/api/https-entry')[1]),{'url':self.origin})
   self.assertEqual(self.request('/https-entry.js')[0],200)
  for value in ['http://tv.tail123.ts.net','https://evil.example','https://u:p@tv.tail123.ts.net','https://tv.tail123.ts.net/path','https://tv.tail123.ts.net:65536']:
   with patch.dict(os.environ,{'TAOHUB_TAILSCALE_HTTPS_URL':value}):
    with self.assertRaises(ValueError):app.tailscale_origin()

class SetupTests(unittest.TestCase):
 def setUp(self):
  spec=importlib.util.spec_from_file_location('https_setup',Path(__file__).resolve().parents[1]/'tailscale-https.py');self.m=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.m)
 def test_installer_detection_uses_real_helper_and_optional_skip(self):
  import shutil,subprocess
  root=Path(__file__).resolve().parents[1]
  with tempfile.TemporaryDirectory() as d:
   folder=Path(d);tools=folder/'bin';tools.mkdir();shutil.copy2(root/'tailscale-https.py',folder/'tailscale-https.py')
   executable=tools/'tailscale';executable.write_text("#!/bin/sh\ncase \"$*\" in\n 'status --json') printf '%s' '{\"BackendState\":\"Running\",\"Self\":{\"DNSName\":\"tv.tail123.ts.net.\"},\"CertDomains\":[\"tv.tail123.ts.net\"]}' ;;\n 'serve status --json') printf '{}' ;;\n *) exit 99;;\nesac\n");executable.chmod(0o755)
   env={**os.environ,'PATH':str(tools)+':'+os.environ['PATH'],'HTTPS_ROOT':str(folder),'INSTALL_SOURCE':str(root/'install.sh')}
   command='source "$INSTALL_SOURCE"; TAOHUB_ROOT="$HTTPS_ROOT"; TAILSCALE_HTTPS=auto; tailscale_https_prepare; [[ "$HTTPS_OVERLAY" == 1 ]]; TAILSCALE_HTTPS=off; tailscale_https_prepare; [[ "$HTTPS_OVERLAY" == 0 ]]'
   result=subprocess.run(['bash','-c',command],env=env,capture_output=True,text=True);self.assertEqual(result.returncode,0,result.stdout+result.stderr)
   self.assertTrue((folder/'compose.tailscale.yaml').exists())
 def test_discovery_requires_cert_enabled_and_running(self):
  data={'BackendState':'Running','Self':{'DNSName':'tv.tail123.ts.net.'},'CertDomains':['tv.tail123.ts.net']}
  with patch.object(self.m,'run',side_effect=[json.dumps(data),'{}']):self.assertEqual(self.m.discover('mock')[0],'tv.tail123.ts.net')
  data['CertDomains']=None
  with patch.object(self.m,'run',return_value=json.dumps(data)):
   with self.assertRaisesRegex(RuntimeError,'certificate issuance'):self.m.discover('mock')
 def test_existing_services_choose_separate_port(self):
  existing={'TCP':{'443':{'HTTPS':True}},'Web':{'tv.tail123.ts.net:443':{'Handlers':{'/':{'Proxy':'https+insecure://127.0.0.1:8443'}}}}}
  with patch.object(self.m,'host_port_available',side_effect=lambda port:port!=8443):self.assertEqual(self.m.choose(existing),10000)
  with patch.object(self.m,'host_port_available',return_value=True):self.assertEqual(self.m.choose(existing),8443)
  self.assertEqual(self.m.route(existing,'tv.tail123.ts.net',443),{'Proxy':'https+insecure://127.0.0.1:8443'})
 def test_prepare_enable_preserve_routes_idempotent_and_reject_conflicts(self):
  dns='tv.tail123.ts.net';existing={'TCP':{'443':{'HTTPS':True}},'Web':{dns+':443':{'Handlers':{'/':{'Proxy':'http://127.0.0.1:1234'}}}}}
  with tempfile.TemporaryDirectory() as d,patch.object(self.m,'cli',return_value='mock'),patch.object(self.m,'discover',return_value=(dns,existing)),patch.object(self.m.socket,'socket'):
   with patch('sys.argv',['setup','prepare','--directory',d]):self.m.main();self.m.main()
   self.assertIn('8443',Path(d,'compose.tailscale.yaml').read_text())
   after=json.loads(json.dumps(existing));after['TCP']['8443']={'HTTPS':True};after['Web'][dns+':8443']={'Handlers':{'/':{'Proxy':'http://127.0.0.1:18787'}}}
   with patch.object(self.m.socket,'create_connection'),patch.object(self.m,'run',side_effect=['',json.dumps(after)]) as run,patch('sys.argv',['setup','enable','--directory',d]):
    self.m.main();self.assertEqual(run.call_args_list[0].args,('mock','serve','--bg','--yes','--https=8443','http://127.0.0.1:18787'))
   Path(d,'compose.tailscale.yaml').write_text('unrelated')
   with patch('sys.argv',['setup','prepare','--directory',d]):
    with self.assertRaisesRegex(RuntimeError,'preserved'):self.m.main()
