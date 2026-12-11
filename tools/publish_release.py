#!/usr/bin/env python3
"""Publish/verify one source release for a reviewed, pushed main commit. No deployment."""
import argparse,hashlib,json,re,shutil,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_release
ROOT=Path(__file__).resolve().parents[1]
REPO='HKQR916/taohub'
REMOTE='https://github.com/'+REPO+'.git'

def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT).decode().strip()
def ensure_main(commit):
 if git('remote','get-url','origin')!=REMOTE or git('branch','--show-current')!='main':raise RuntimeError('Unexpected repository or branch')
 git('fetch','origin','main')
 if git('rev-parse','HEAD')!=commit or git('rev-parse','origin/main')!=commit:raise RuntimeError('Main moved; reconcile before release publication')
def base_version(readme):
 m=re.search(r'^#{1,3}\s+(v\d+\.\d+\.\d+)(?:\s|$)',readme,re.M)
 if not m:raise RuntimeError('Application README needs its current version heading')
 return m[1]
def next_tag(base,releases,tags):
 used=set(tags)|{r['tag_name'] for r in releases};numbers=[]
 for tag in used:
  m=re.fullmatch(re.escape(base)+r'(?:\.(\d+))?',tag)
  if m:numbers.append(int(m[1] or 0))
 return base if not numbers else base+'.'+str(max(numbers)+1)
def existing_release(releases,commit):
 matches=[r for r in releases if r.get('target_commitish')==commit]
 if len(matches)>1:raise RuntimeError('Multiple releases target this commit; review manually')
 return matches[0] if matches else None

class GitHub:
 def __init__(self):
  self.cli=shutil.which('gh')
  config=ROOT/'.git/taohub-sync/cli.json'
  if not self.cli and config.exists():self.cli=json.loads(config.read_text()).get('executable')
  if not self.cli or not Path(self.cli).is_file():raise RuntimeError('Authenticated GitHub CLI is required for release assets')
 def run(self,*args):return subprocess.check_output([self.cli,*args],cwd=ROOT)
 def api(self,path,data=None,method=None):
  args=[self.cli,'api','repos/'+REPO+'/'+path]
  if data is not None:args+=['--method',method or 'PATCH','--input','-']
  return json.loads(subprocess.check_output(args,cwd=ROOT,input=None if data is None else json.dumps(data).encode()))
 def releases(self):
  pages=json.loads(self.run('api','repos/'+REPO+'/releases?per_page=100','--paginate','--slurp'))
  return [r for page in pages for r in page]
 def create(self,tag,commit,notes):
  # POST returns the new resource; a list read immediately afterward may be stale.
  return self.api('releases',{'tag_name':tag,'target_commitish':commit,'name':'TaoHub '+tag+' — Ubuntu & Synology installer','draft':True,'body':notes.read_text()},method='POST')
 def upload(self,tag,paths):self.run('release','upload',tag,*map(str,paths),'--repo',REPO)
 def get(self,ident):return self.api('releases/'+str(ident))
 def publish(self,ident):return self.api('releases/'+str(ident),{'draft':False,'make_latest':'true'})
 def latest(self):return self.api('releases/latest')

def verify_assets(release,out,complete=True):
 expected={p.name:p for p in sorted(Path(out).iterdir()) if p.is_file()}
 seen=set()
 for asset in release['assets']:
  name=asset['name']
  if name in seen or name not in expected:raise RuntimeError('Unexpected or duplicate release asset')
  seen.add(name);p=expected[name]
  if asset['state']!='uploaded' or asset['size']!=p.stat().st_size or asset.get('digest')!='sha256:'+hashlib.sha256(p.read_bytes()).hexdigest():raise RuntimeError('Release asset mismatch; existing assets will not be overwritten: '+name)
 if complete and seen!=set(expected):raise RuntimeError('Incomplete release assets')
 return [p for name,p in expected.items() if name not in seen]

def upload_missing(client,release,out):
 for attempt in range(3):
  missing=verify_assets(release,out,complete=False)
  if not missing:return release
  if not release['draft']:raise RuntimeError('Published release is missing assets; refusing to overwrite')
  try:client.upload(release['tag_name'],missing)
  except subprocess.CalledProcessError:
   if attempt==2:raise
   time.sleep(2)
  # Re-read by ID, uploading only still-missing files after a partial failure.
  release=client.get(release['id'])
 verify_assets(release,out)
 return release

def verify_archive(out,meta,commit):
 entries={}
 for line in git('ls-tree','-r',commit+':'+build_release.SOURCE).splitlines():
  info,name=line.split('\t',1);mode,kind,sha=info.split();entries[name]=(mode,sha)
 seen=set();epoch=int(git('show','-s','--format=%ct',commit))
 with tarfile.open(Path(out)/meta['archive']) as archive:
  for member in archive:
   if member.mtime!=epoch:raise RuntimeError('Archive timestamp mismatch')
   if member.isdir():continue
   name=member.name.removeprefix('harbour-tv/')
   if not member.isfile() or name not in entries or name in seen:raise RuntimeError('Unexpected archive member')
   data=archive.extractfile(member).read();mode,sha=entries[name]
   if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=sha or bool(member.mode&0o111)!=(mode=='100755'):raise RuntimeError('Archive source/mode mismatch: '+name)
   seen.add(name)
 if seen!=set(entries):raise RuntimeError('Archive is missing committed application files')
 subprocess.run(['sha256sum','-c','SHA256SUMS'],cwd=out,check=True)
 return len(seen)

def public_check(out,tag,commit,state):
 download=state/'public-install-taohub.sh'
 subprocess.run(['curl','--fail','--silent','--show-error','--location','--proto','=https','--proto-redir','=https','--retry','3','--connect-timeout','15','--max-time','120','https://github.com/'+REPO+'/releases/latest/download/install-taohub.sh','-o',str(download)],check=True)
 if download.read_bytes()!=(out/'install-taohub.sh').read_bytes():raise RuntimeError('Public latest installer differs from this release')
 destination=state/'public-extracted'
 with (state/'public-download.log').open('w') as log:
  subprocess.run(['bash',str(download),'--platform','synology','--download-only','--directory',str(destination)],stdout=log,stderr=subprocess.STDOUT,check=True)
 count=0
 for line in git('ls-tree','-r',commit+':'+build_release.SOURCE).splitlines():
  info,name=line.split('\t',1);mode,kind,sha=info.split();p=destination/name
  if not p.is_file() or p.is_symlink():raise RuntimeError('Public extraction is incomplete')
  data=p.read_bytes()
  if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=sha or bool(p.stat().st_mode&0o111)!=(mode=='100755'):raise RuntimeError('Public source/mode mismatch: '+name)
  count+=1
 if (destination/'.env').exists():raise RuntimeError('Download-only unexpectedly created runtime configuration')
 return {'latest_installer_matches':True,'download_only_passed':True,'source_files_verified':count,'services_started':False}

def publish(commit=None,client=None):
 commit=git('rev-parse',(commit or 'HEAD')+'^{commit}');ensure_main(commit)
 # Execute only committed publication tooling, even if other worktree edits exist.
 for name in ['tools/publish_release.py','tools/build_release.py']:
  if (ROOT/name).read_bytes()!=subprocess.check_output(['git','show',commit+':'+name],cwd=ROOT):raise RuntimeError('Publication tooling has uncommitted changes: '+name)
 client=client or GitHub();releases=client.releases();release=existing_release(releases,commit)
 base=base_version(git('show',commit+':'+build_release.SOURCE+'/README.md'))
 tags=[line.split('\t',1)[1].removeprefix('refs/tags/') for line in git('ls-remote','--tags','origin').splitlines() if line and not line.endswith('^{}')]
 tag=release['tag_name'] if release else next_tag(base,releases,tags)
 if not re.fullmatch(re.escape(base)+r'(?:\.\d+)?',tag):raise RuntimeError('Existing release version differs from application series')
 state_root=ROOT/'.git/taohub-releases';state_root.mkdir(exist_ok=True)
 state=Path(tempfile.mkdtemp(prefix=tag+'-',dir=state_root));out=state/'assets'
 meta=build_release.build(commit,tag,out);count=verify_archive(out,meta,commit)
 notes=state/'notes.md'
 notes.write_text('# TaoHub '+tag+'\n\n'+git('log','-1','--format=%s',commit)+'\n\nApplication series: '+base+'. Source commit: `'+commit+'`.\n\nOne source package for Ubuntu 22.04+ and Synology DSM. Quick installation commands\ninclude AVS+; Intel GPU / CPU mode is detected by the existing installers.\nThis is a source package: the first install builds media tools locally.\nSynology needs Container Manager / Docker installed first.\n\n[English README](https://github.com/'+REPO+'#readme) · [繁體中文（香港）](https://github.com/'+REPO+'/blob/main/README.zh-HK.md) · [日本語](https://github.com/'+REPO+'/blob/main/README.ja.md)\n\nAssets: versioned source tar.gz, install-taohub.sh, SHA256SUMS and release.json.\nThe downloader verifies its pinned archive hash and refuses existing folders.\nKeep existing configuration, Compose projects/overlays and data when upgrading.\nNo production deployment or hardware compatibility test is implied.\n')
 if release is None:release=client.create(tag,commit,notes)
 if release.get('target_commitish')!=commit:raise RuntimeError('Release target mismatch')
 release=upload_missing(client,release,out);verify_assets(release,out)
 ensure_main(commit)
 if release['draft']:release=client.publish(release['id'])
 if release['draft'] or client.latest()['tag_name']!=tag:raise RuntimeError('Correct release is not published/latest')
 tag_ref=git('ls-remote','origin','refs/tags/'+tag).split()
 if not tag_ref or tag_ref[0]!=commit:raise RuntimeError('Published tag differs from reviewed commit')
 verification=public_check(out,tag,commit,state)
 receipt={'commit_sha':commit,'tag':tag,'url':'https://github.com/'+REPO+'/releases/tag/'+tag,'archive_sha256':meta['archive_sha256'],'archive_bytes':(out/meta['archive']).stat().st_size,'application_files':count,'verification':verification,'evidence_directory':str(state)}
 (ROOT/'.git/taohub-sync').mkdir(exist_ok=True)
 (ROOT/'.git/taohub-sync/release.json').write_text(json.dumps(receipt,indent=2)+'\n')
 return receipt

if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--commit',default='HEAD');args=ap.parse_args()
 try:print(json.dumps(publish(args.commit),indent=2))
 except (OSError,RuntimeError,ValueError,subprocess.CalledProcessError) as error:sys.exit('Release incomplete (pushed source and any draft are retained): '+str(error))
