import gzip,hashlib,importlib.util,io,json,os,subprocess,tarfile,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('release',ROOT/'tools/build_release.py');release=importlib.util.module_from_spec(spec);spec.loader.exec_module(release)
class Bootstrap(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name);self.archive=self.base/'fixture.tar.gz';self.fake=self.base/'bin';self.fake.mkdir();self.trace=self.base/'trace';self.script=self.base/'install.sh'
  (self.fake/'curl').write_text('#!/bin/bash\nwhile (($#));do if [[ $1 == -o ]];then cp "$FIXTURE_ARCHIVE" "$2";exit;fi;shift;done\nexit 2\n');(self.fake/'curl').chmod(0o755)
  (self.fake/'id').write_text('#!/bin/bash\necho 0\n');(self.fake/'id').chmod(0o755)
  self.env={**os.environ,'PATH':str(self.fake)+':'+os.environ['PATH'],'FIXTURE_ARCHIVE':str(self.archive),'TRACE':str(self.trace)}
 def archive_with(self,extra=None):
  with tarfile.open(self.archive,'w:gz') as a:
   for directory in ['harbour-tv/','harbour-tv/subdir/']:
    m=tarfile.TarInfo(directory);m.type=tarfile.DIRTYPE;m.mode=0o755;a.addfile(m)
   for name in ['install.sh','install-synology.sh','server.py','.env.example']:
    data=("#!/bin/bash\nprintf '%s\\n' \"${0##*/}\" \"$@\" > \"$TRACE\"\n" if name.endswith('.sh') else 'fixture').encode();m=tarfile.TarInfo('harbour-tv/'+name);m.size=len(data);m.mode=0o644;a.addfile(m,io.BytesIO(data))
   if extra:
    m=tarfile.TarInfo(extra);m.size=0;a.addfile(m,io.BytesIO())
  sha=hashlib.sha256(self.archive.read_bytes()).hexdigest();self.script.write_text((ROOT/'tools/release-install.sh').read_text().replace('@RELEASE_TAG@','v0.32.7').replace('@ARCHIVE_SHA256@',sha))
 def run_script(self,*args):return subprocess.run(['bash',str(self.script),'--directory',str(self.base/'harbour-tv'),*args],cwd=self.base,env=self.env,capture_output=True,text=True)
 def test_ubuntu_delegates_and_preserves_arguments(self):
  self.archive_with();r=self.run_script('--platform','ubuntu','--avs-plus','--device','space value');self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(self.trace.read_text().splitlines(),['install.sh','--avs-plus','--device','space value']);self.assertFalse(list(self.base.glob('.taohub-download.*')))
 def test_synology_delegates(self):
  self.archive_with();r=self.run_script('--platform','synology','--cpu','--avs-plus');self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(self.trace.read_text().splitlines(),['install-synology.sh','--cpu','--avs-plus'])
 def test_download_only_does_not_start_installer(self):
  self.archive_with();r=self.run_script('--download-only');self.assertEqual(r.returncode,0,r.stderr);self.assertTrue((self.base/'harbour-tv/.env.example').exists());self.assertFalse(self.trace.exists())
 def test_corrupt_archive_not_extracted(self):
  self.archive_with();self.archive.write_bytes(self.archive.read_bytes()+b'corrupt');r=self.run_script('--download-only');self.assertNotEqual(r.returncode,0);self.assertFalse((self.base/'harbour-tv').exists());self.assertFalse(self.trace.exists())
 def test_existing_destination_and_symlink_preserved(self):
  self.archive_with();dest=self.base/'harbour-tv';dest.mkdir();(dest/'settings').write_text('keep');self.assertNotEqual(self.run_script().returncode,0);self.assertEqual((dest/'settings').read_text(),'keep');(dest/'settings').unlink();dest.rmdir();dest.symlink_to(self.base/'absent');self.assertNotEqual(self.run_script().returncode,0);self.assertTrue(dest.is_symlink())
 def test_traversal_rejected_even_with_matching_digest(self):
  self.archive_with('harbour-tv/../escape');r=self.run_script('--download-only');self.assertNotEqual(r.returncode,0);self.assertFalse((self.base/'harbour-tv').exists());self.assertFalse((self.base/'escape').exists())

class Packaging(unittest.TestCase):
 def test_immutable_complete_bundle_and_pinned_installer(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);src=root/release.SOURCE;src.mkdir(parents=True);(root/'tools').mkdir();(root/'tools/release-install.sh').write_text((ROOT/'tools/release-install.sh').read_text())
   required=['install.sh','install-synology.sh','server.py','.env.example','build-media.sh','mheg-build/SOURCE.json','mheg-build/vendor/LICENSE','bml-build/package-lock.json','web/bml-frame.html','web/vendor/hls.LICENSE','THIRD_PARTY.md']
   for name in required:p=src/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('synthetic fixture')
   def git(*args):return subprocess.check_output(['git',*args],cwd=root,stderr=subprocess.DEVNULL)
   git('init','-b','main');git('config','user.name','Fixture');git('config','user.email','fixture@example.invalid');git('add','.')
   with patch.dict(os.environ,{'GIT_AUTHOR_DATE':'2001-01-01T00:00:00+00:00','GIT_COMMITTER_DATE':'2001-01-01T00:00:00+00:00'}):git('commit','-m','Synthetic release')
   (src/'server.py').write_text('uncommitted edit');(src/'.env').write_text('private fixture')
   with patch.object(release,'ROOT',root):
    meta=release.build('HEAD','v0.32.7',root/'out');other=release.build('HEAD','v0.32.7',root/'out2')
    with self.assertRaises(ValueError):release.build('HEAD','v0.32.7',root/'out')
   self.assertEqual(meta['archive_sha256'],other['archive_sha256'])
   archive=root/'out'/meta['archive']
   with tarfile.open(archive) as a:
    self.assertTrue(all(m.mtime==978307200 for m in a.getmembers()));self.assertNotIn('harbour-tv/.env',a.getnames());self.assertEqual(a.extractfile('harbour-tv/server.py').read(),b'synthetic fixture')
   installer=(root/'out/install-taohub.sh').read_text();self.assertIn(meta['archive_sha256'],installer);self.assertNotIn('@RELEASE_TAG@',installer)
   subprocess.run(['bash','-n',str(root/'out/install-taohub.sh')],check=True)
if __name__=='__main__':unittest.main()
