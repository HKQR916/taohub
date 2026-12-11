import hashlib,importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('publisher',ROOT/'tools/publish_release.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ReleasePolicy(unittest.TestCase):
 def test_application_heading_and_invalid_heading(self):
  self.assertEqual(m.base_version('### v0.32.7 — current\n# v0.31.0 old'),'v0.32.7')
  with self.assertRaises(RuntimeError):m.base_version('no version')
 def test_revision_reserves_drafts_and_orphan_tags(self):
  self.assertEqual(m.next_tag('v0.32.7',[],[]),'v0.32.7')
  releases=[{'tag_name':'v0.32.7.1'},{'tag_name':'v0.32.7.2','draft':True},{'tag_name':'v0.31.0.99'}]
  self.assertEqual(m.next_tag('v0.32.7',releases,['v0.32.7.4','v0.32.7']),'v0.32.7.5')
 def test_resume_by_commit_without_duplicates(self):
  r={'tag_name':'v0.32.7.2','target_commitish':'fixture','draft':True}
  self.assertIs(m.existing_release([r],'fixture'),r)
  self.assertIsNone(m.existing_release([r],'other'))
  with self.assertRaises(RuntimeError):m.existing_release([r,dict(r)],'fixture')
 def test_assets_match_digests_and_resume_missing_only(self):
  with tempfile.TemporaryDirectory() as d:
   out=Path(d);(out/'a').write_bytes(b'alpha');(out/'b').write_bytes(b'beta')
   asset={'name':'a','state':'uploaded','size':5,'digest':'sha256:'+hashlib.sha256(b'alpha').hexdigest()}
   r={'assets':[asset]};self.assertEqual(m.verify_assets(r,out,complete=False),[out/'b'])
   with self.assertRaisesRegex(RuntimeError,'Incomplete'):m.verify_assets(r,out)
   asset['digest']='sha256:'+'0'*64
   with self.assertRaisesRegex(RuntimeError,'not be overwritten'):m.verify_assets(r,out,complete=False)
 def test_duplicate_or_extra_asset_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   out=Path(d);(out/'a').write_bytes(b'a');a={'name':'a','state':'uploaded','size':1,'digest':'sha256:'+hashlib.sha256(b'a').hexdigest()}
   for assets in [[a,a],[dict(a,name='unrelated')]]:
    with self.assertRaisesRegex(RuntimeError,'Unexpected or duplicate'):m.verify_assets({'assets':assets},out)
 def test_public_installer_mismatch_never_executes_script(self):
  with tempfile.TemporaryDirectory() as d:
   state=Path(d);out=state/'assets';out.mkdir();(out/'install-taohub.sh').write_text('expected')
   def downloaded(args,**kwargs):Path(args[-1]).write_text('wrong download')
   with patch.object(m.subprocess,'run',side_effect=downloaded) as run:
    with self.assertRaisesRegex(RuntimeError,'differs'):m.public_check(out,'v0.32.7.2','fixture',state)
   self.assertEqual(run.call_count,1)
if __name__=='__main__':unittest.main()
