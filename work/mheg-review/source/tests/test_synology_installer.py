"""Real DSM installer against mock Docker/devices; no NAS or daemon mutation."""
import ast,os,shlex,shutil,subprocess,tempfile,unittest
from pathlib import Path
from test_installer import MOCKS
APP=Path(__file__).resolve().parents[1]
EXTRA=r'''
is_synology() { [[ ${MOCK_DSM:-1} == 1 ]]; }
port_busy() { [[ ${MOCK_BUSY:-0} == 1 ]]; }
docker() {
 record docker "$@"
 case "$1 ${2:-}" in
 'context inspect') printf '%s' "${MOCK_ENDPOINT:-unix:///var/run/docker.sock}";;
 'compose version') [[ ${MOCK_COMPOSE:-1} == 1 ]];;
 'info '*) [[ ${MOCK_DAEMON:-1} == 1 ]];;
 'ps '*) [[ ${MOCK_EXISTING:-0} == 0 ]] || printf fixture;;
 'image inspect') [[ ${MOCK_IMAGE:-1} == 1 ]];;
 'build '*) return "${MOCK_BUILD_EXIT:-0}";;
 'compose '*) return "${MOCK_CONFIG_EXIT:-0}";;
 *) return 90;;
 esac
}
'''
class SynologyInstallerTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'NAS project';self.root.mkdir();self.log=Path(self.tmp.name)/'calls'
  for name in ('install.sh','install-synology.sh','.env.example','Dockerfile','Dockerfile.cpu','build-media.sh','server.py','tvh_profiles.py','font_settings.py','web/index.html'):
   dest=self.root/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(APP/name,dest)
 def tearDown(self):self.tmp.cleanup()
 def run_script(self,*args,**env):
  text='source '+shlex.quote(str(self.root/'install-synology.sh'))+'\n'+MOCKS+'\n'+EXTRA+'\nsynology_main "$@"\n'
  environ={**os.environ,'TAOHUB_TEST_LOG':str(self.log),**{k:str(v) for k,v in env.items()}};environ.pop('DOCKER_HOST',None);environ.pop('DOCKER_CONTEXT',None)
  result=subprocess.run(['bash','-c',text,'test',*args],env=environ,capture_output=True,text=True,timeout=10);self.calls=self.log.read_text() if self.log.exists() else '';return result
 def good(self,result):self.assertEqual(result.returncode,0,result.stdout+result.stderr+self.calls)
 def test_cpu_and_custom_port_no_host_package_changes(self):
  self.good(self.run_script('--cpu','--port','8788','--bind','100.100.233.20','--avs-plus'))
  text=(self.root/'compose.synology.yaml').read_text();self.assertIn('PORT: "8788"',text);self.assertIn('HOST: "100.100.233.20"',text);self.assertNotIn('devices:',text);self.assertIn('Dockerfile.cpu',self.calls);self.assertIn('ENABLE_AVS_PLUS=1',self.calls);self.assertNotIn('apt-get',self.calls);self.assertNotIn('systemctl',self.calls);self.assertEqual((self.root/'.env').stat().st_mode&0o777,0o600)
 def test_intel_gid_and_existing_environment_preserved(self):
  original='TVH_PASSWORD=synthetic-fixture\n';(self.root/'.env').write_text(original)
  self.good(self.run_script('--intel',MOCK_ARCH='x86_64',MOCK_NODES='/dev/dri/renderD129',MOCK_INTEL='/dev/dri/renderD129',MOCK_GID=937))
  text=(self.root/'compose.synology.yaml').read_text();self.assertIn('/dev/dri/renderD129:/dev/dri/renderD129',text);self.assertIn('"937"',text);self.assertIn('VAAPI_DEVICE: "/dev/dri/renderD129"',text);self.assertEqual((self.root/'.env').read_text(),original)
 def test_check_does_not_write_or_build(self):
  before=set(self.root.rglob('*'));self.good(self.run_script('--check','--cpu'));self.assertEqual(before,set(self.root.rglob('*')));self.assertNotIn('docker|build|',self.calls);self.assertNotIn('|up|',self.calls)
 def test_loaded_image_skips_compilation(self):
  self.good(self.run_script('--cpu','--image','fixture:local'));self.assertNotIn('docker|build|',self.calls);self.assertIn('image: "fixture:local"',(self.root/'compose.synology.yaml').read_text())
 def test_existing_projects_busy_ports_and_remote_context_refused(self):
  for env in ({'MOCK_EXISTING':1},{'MOCK_BUSY':1},{'MOCK_ENDPOINT':'tcp://remote.example:2375'},{'MOCK_DSM':0}):
   with self.subTest(env=env):self.assertNotEqual(self.run_script('--cpu',**env).returncode,0);self.assertFalse((self.root/'compose.synology.yaml').exists())
 def test_invalid_options_and_env_symlink_refused(self):
  for args in (('--port','0'),('--port','65536'),('--bind','999.1.1.1'),('--project','../unsafe')):
   with self.subTest(args=args):self.assertNotEqual(self.run_script('--cpu',*args).returncode,0)
  (self.root/'.env').symlink_to(self.root/'.env.example');self.assertNotEqual(self.run_script('--cpu').returncode,0)
 def test_build_failure_never_starts_container(self):
  self.assertNotEqual(self.run_script('--cpu',MOCK_BUILD_EXIT=1).returncode,0);self.assertNotIn('|up|',self.calls);self.assertFalse((self.root/'compose.synology.yaml').exists())
 def test_all_runtime_python_imports_copied_in_every_dockerfile(self):
  imports=set()
  for node in ast.walk(ast.parse((APP/'server.py').read_text())):
   if isinstance(node,ast.Import):imports.update(a.name.split('.')[0]+'.py' for a in node.names)
   elif isinstance(node,ast.ImportFrom) and node.module:imports.add(node.module.split('.')[0]+'.py')
  imports={p for p in imports if (APP/p).is_file()}|{'server.py','tvh_profiles.py'}
  for name in ('Dockerfile','Dockerfile.cpu','Dockerfile.system-ffmpeg'):
   line=next(l for l in (APP/name).read_text().splitlines() if l.startswith('COPY server.py '));self.assertTrue(imports<=set(line.split()),name+': '+str(imports-set(line.split())))
