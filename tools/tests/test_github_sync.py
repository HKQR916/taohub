import importlib.util,unittest,tempfile,subprocess
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'github_sync.py';s=importlib.util.spec_from_file_location('sync',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Review(unittest.TestCase):
 def test_required_source_assets_and_provenance_allowed(self):
  for p in ['AGENTS.md','tools/github_sync.py','work/mheg-review/source/bml-build/package-lock.json','work/mheg-review/source/mheg-build/vendor/test.cpp','work/mheg-review/source/web/fonts/NotoSansJP-VF.ttf','work/mheg-review/source/bml-build/receiver.ts']:
   self.assertTrue(m.allowed(p),p)
 def test_runtime_and_private_paths_rejected(self):
  for p in ['work/archive/test.py','Photo.zip','work/mheg-review/source/.env','work/mheg-review/source/access.json','work/mheg-review/source/tvh-profiles/a/server.py','work/mheg-review/source/certs/a.crt','work/mheg-review/source/build/a.py','work/mheg-review/source/node_modules/a.js','work/mheg-review/source/credentials.local.json','work/mheg-review/source/capture.mp4']:
   self.assertFalse(m.allowed(p),p)
 def test_public_readme_assets_are_explicitly_bounded(self):
  for path in ['README.zh-HK.md','README.ja.md','docs/RELEASING.md','tools/build_release.py','tools/publish_release.py','tools/tests/test_publish_release.py','tools/release-install.sh','tools/tests/test_release.py','docs/screenshots/README.md',*m.SCREENSHOT_FILES]:
   self.assertTrue(m.allowed(path),path)
  for path in ['docs/screenshots/unknown.png','docs/screenshots/access.json','docs/private.md','docs/screenshots/nested/01-live-tv.png']:
   self.assertFalse(m.allowed(path),path)
 def test_sensitive_patterns_and_synthetic_fixture_distinction(self):
  path='work/mheg-review/source/server.py'
  self.assertIn('github-token',m.issues(path,('ghp_'+'a'*36).encode()))
  self.assertIn('api-key',m.issues(path,('sk-'+'a'*32).encode()))
  self.assertIn('private-key',m.issues(path,b'-----BEGIN '+b'OPENSSH PRIVATE KEY-----'))
  self.assertFalse(m.issues(path,b"PASSWORD='fixture-password-11'; URL='https://receiver.example/'"))
  self.assertTrue(m.issues(path,b'',symlink=True))
 def test_native_publish_preserves_unrelated_worktree_edits(self):
  with tempfile.TemporaryDirectory() as d:
   base=Path(d);remote=base/'remote.git';repo=base/'repo';repo.mkdir()
   def run(*args,cwd=repo):return subprocess.check_output(['git',*args],cwd=cwd,stderr=subprocess.DEVNULL)
   run('init','--bare',str(remote));run('init','-b','main');run('config','user.name','Synthetic Test');run('config','user.email','test@example.invalid');run('remote','add','origin',str(remote))
   source=repo/m.SOURCE;source.mkdir(parents=True);a=source/'alpha.py';b=source/'beta.py';a.write_text('old alpha');b.write_text('old beta')
   run('add','.');run('commit','-m','Synthetic baseline');run('push','-u','origin','main');a.write_text('new alpha');b.write_text('unrelated beta edit')
   run('add',str(b.relative_to(repo)))
   with patch.object(m,'ROOT',repo),patch.object(m,'REMOTE',str(remote)):
    with self.assertRaisesRegex(RuntimeError,'outside this batch'):m.prepare(SimpleNamespace(paths=[str(a.relative_to(repo))],all_reviewed=False))
   # Only the test's own staged beta is restored; the worktree edit must survive.
   run('restore','--staged',str(b.relative_to(repo)))
   with patch.object(m,'ROOT',repo),patch.object(m,'REMOTE',str(remote)),patch.object(m,'publish_release',return_value={'tag':'synthetic'}) as publisher:
    result=m.publish(SimpleNamespace(paths=[str(a.relative_to(repo))],all_reviewed=False,message='Synthetic reviewed alpha'))
   publisher.assert_called_once_with(result['commit_sha'])
   self.assertEqual(result['release'],{'tag':'synthetic'})
   self.assertEqual(result['commit_sha'],result['remote_sha'])
   self.assertEqual(run('show','origin/main:'+str(a.relative_to(repo))).decode(),'new alpha')
   self.assertEqual(run('show','origin/main:'+str(b.relative_to(repo))).decode(),'old beta')
   self.assertEqual(b.read_text(),'unrelated beta edit');self.assertIn('beta.py',run('status','--short').decode())
   args=SimpleNamespace(paths=[str(a.relative_to(repo))],all_reviewed=False,message='Retry release')
   with patch.object(m,'ROOT',repo),patch.object(m,'REMOTE',str(remote)),patch.object(m,'publish_release',side_effect=RuntimeError('release failed')):
    with self.assertRaisesRegex(RuntimeError,'release failed'):m.publish(args)
   self.assertEqual(run('rev-parse','HEAD').decode().strip(),result['commit_sha'])
   self.assertEqual(b.read_text(),'unrelated beta edit')
   with patch.object(m,'ROOT',repo),patch.object(m,'REMOTE',str(remote)),patch.object(m,'publish_release',return_value={'tag':'resumed'}) as retry:
    self.assertEqual(m.publish(args),{'unchanged':True,'release':{'tag':'resumed'}})
   retry.assert_called_once_with(result['commit_sha'])
if __name__=='__main__':unittest.main()
