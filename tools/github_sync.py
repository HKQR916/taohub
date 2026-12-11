#!/usr/bin/env python3
"""Review/stage a bounded GitHub snapshot; publishing uses the connected GitHub tools.

No credential storage, force push, service access or filesystem watcher.
"""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REMOTE='https://github.com/HKQR916/taohub.git'
SOURCE='work/mheg-review/source/'
ROOT_FILES={'.gitignore','AGENTS.md','README.md','README.zh-HK.md','README.ja.md','docs/RELEASING.md','HANDOFF.md','GITHUB-SYNC.md','tools/github_sync.py','tools/tests/test_github_sync.py','tools/build_release.py','tools/publish_release.py','tools/tests/test_publish_release.py','tools/release-install.sh','tools/tests/test_release.py'}
SCREENSHOT_FILES={
 'docs/screenshots/01-live-tv.png',
 'docs/screenshots/02-playback-settings.png',
 'docs/screenshots/03-mheg-stock.png',
 'docs/screenshots/04-mheg-tvbar.png',
 'docs/screenshots/05-channel-home.png',
 'docs/screenshots/06-bml-ntv.png',
 'docs/screenshots/07-arib-captions.png',
 'docs/screenshots/08-arib-background.png',
 'docs/screenshots/09-bilingual-captions.png',
 'docs/screenshots/10-bml-nhk.png',
 'docs/screenshots/11-radio.png',
 'docs/screenshots/12-avs-playback.png',
 'docs/screenshots/13-programme-guide.png',
 'docs/screenshots/14-recordings.png',
 'docs/screenshots/15-recording-player.png',
 'docs/screenshots/16-atsc-closed-captions.png',
 'docs/screenshots/17-atsc-live.png',
 'docs/screenshots/18-atsc-bilingual.png',
 'docs/screenshots/19-atsc-nbc.png',
 'docs/screenshots/20-closed-caption-settings.png',
 'docs/screenshots/README.md',
}
PRIVATE_NAMES={'connection.json','access.json','subtitle-translation.json','translation-usage.json','channel-visibility.json','playback-preferences.json','playback-defaults.json','transcoding-defaults.json','receiver-settings.json','cc-settings.json','remembered-sessions.json','receiver-accounts.json','bml-storage.json','interface-fonts.json','tvh-servers.json','credentials.json','secrets.json','token.json','tokens.json','compose.synology.yaml','compose.tailscale.yaml','tailscale-https.state.json'}
PRIVATE_PARTS={'node_modules','__pycache__','.build','build','.git','.cache','.venv','venv','data','captures','certs','tvh-profiles','recordings-private','fixtures-private'}
PRIVATE_SUFFIX={'.pem','.key','.p12','.pfx','.jks','.keystore','.sqlite','.sqlite3','.db','.log','.zip','.gz','.xz','.tgz','.7z','.apk','.mp4','.mkv','.wav','.aac','.m4s','.tmp','.bak','.pyc','.sock'}
PATTERNS={
 'private-key':re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
 'github-token':re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b'),
 'api-key':re.compile(rb'\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{24,}\b'),
 'google-api-key':re.compile(rb'\bAIza[A-Za-z0-9_-]{30,}\b'),
 'aws-access-key':re.compile(rb'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
 'aliyun-access-key':re.compile(rb'\bLTAI[A-Za-z0-9]{16,}\b'),
 'slack-token':re.compile(rb'\bxox[baprs]-[A-Za-z0-9-]{20,}\b'),
}
def git(*args,input=None):return subprocess.check_output(['git',*args],cwd=ROOT,input=input)
def allowed(name):
 p=Path(name)
 if p.is_absolute() or '..' in p.parts or any(x in PRIVATE_PARTS for x in p.parts):return False
 if p.name in PRIVATE_NAMES or p.name.startswith('.env') and p.name!='.env.example' or p.name.endswith('.local.json'):return False
 if p.suffix.lower() in PRIVATE_SUFFIX:return False
 return name in ROOT_FILES or name in SCREENSHOT_FILES or name.startswith(SOURCE)
def issues(name,data,symlink=False):
 out=[]
 if not allowed(name):out.append('path outside publication boundary')
 if symlink:out.append('symlink requires explicit review')
 if len(data)>95*1024*1024:out.append('file too large for normal Git publication')
 for label,pattern in PATTERNS.items():
  if pattern.search(data):out.append(label)
 if name.endswith('.env.example'):
  for line in data.decode('utf8').splitlines():
   if re.match(r'\s*(?:TVH_PASSWORD|API_KEY|TOKEN|SECRET|PASSWORD)\s*=\s*[^\s#]',line):out.append('nonempty example credential')
 return out
def candidates():
 names=set(git('ls-files','-z').decode().split('\0'))|set(git('ls-files','--others','--exclude-standard','-z').decode().split('\0'))
 return sorted(n for n in names if n)
def audit_worktree():
 failures=[]
 for name in candidates():
  p=ROOT/name
  if not p.exists() and not p.is_symlink():
   if not allowed(name):failures.append((name,'unapproved tracked deletion'))
   continue
  if not p.is_file() or p.is_symlink():failures.append((name,'non-regular file'));continue
  for issue in issues(name,p.read_bytes()):failures.append((name,issue))
 if failures:
  for path,kind in failures:print(path+': '+kind,file=sys.stderr)
  raise RuntimeError('Publication review failed; no matching secret values were printed')
 return candidates()
def index_plan():
 entries=[]
 for record in git('ls-files','--stage','-z').split(b'\0'):
  if not record:continue
  meta,raw=record.split(b'\t',1);mode,sha,stage=meta.decode().split();path=raw.decode()
  if stage!='0' or mode not in ('100644','100755'):raise RuntimeError('Unmerged/unsupported index entry: '+path)
  data=git('cat-file','blob',sha)
  if issues(path,data):raise RuntimeError('Index review failed for '+path)
  try:data.decode('utf8');text=True
  except UnicodeDecodeError:text=False
  entries.append(dict(path=path,mode=mode,sha=sha,size=len(data),inline=text and len(data)<=65536))
 base=git('rev-parse','HEAD').decode().strip();upstream=git('rev-parse','origin/main').decode().strip()
 if base!=upstream:raise RuntimeError('Local HEAD differs from origin/main; reconcile before publishing')
 return dict(repository='HKQR916/taohub',branch='main',base_sha=base,tree_sha=git('write-tree').decode().strip(),entries=entries)
def prepare(args):
 paths=audit_worktree()
 if not args.all_reviewed and not args.paths:raise RuntimeError('Choose explicit --path values or --all-reviewed after reviewing the whole batch')
 selected=paths if args.all_reviewed else sorted(set(args.paths))
 if any(not allowed(p) or p not in paths for p in selected):raise RuntimeError('Selected path is outside the reviewed source boundary')
 staged=set(x for x in git('diff','--cached','--name-only','-z').decode().split('\0') if x)
 if staged-set(selected):raise RuntimeError('Index contains changes outside this batch; preserve and review them separately')
 git('fetch','origin','main')
 if git('rev-parse','HEAD')!=git('rev-parse','origin/main'):raise RuntimeError('Remote moved; reconcile without force before staging')
 for i in range(0,len(selected),100):git('add','-A','--',*selected[i:i+100])
 plan=index_plan();out=ROOT/'.git/taohub-sync';out.mkdir(exist_ok=True);(out/'plan.json').write_text(json.dumps(plan,indent=2)+'\n');return plan

def publish_release(commit):
 script=ROOT/'tools/publish_release.py'
 if not script.is_file():raise RuntimeError('Source pushed, but release publisher is missing')
 expected=git('show',commit+':tools/publish_release.py')
 if script.read_bytes()!=expected:raise RuntimeError('Release publisher differs from the committed source')
 log_path=ROOT/'.git/taohub-sync/release-publish.log'
 with log_path.open('w') as log:
  result=subprocess.run([sys.executable,str(script),'--commit',commit],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
 if result.returncode:raise RuntimeError('Source is synchronized; Release incomplete. See '+str(log_path)+' and retry tools/publish_release.py; no existing release was overwritten')
 return json.loads((ROOT/'.git/taohub-sync/release.json').read_text())

def publish(args):
 if not args.message or any(p.search(args.message.encode()) for p in PATTERNS.values()):raise RuntimeError('Provide a reviewed commit message without credentials')
 plan=prepare(args)
 if plan['tree_sha']==git('rev-parse','HEAD^{tree}').decode().strip():return {'unchanged':True,'release':publish_release(plan['base_sha'])}
 # Check native authentication before creating a local commit. No force flag is used.
 git('push','--dry-run','origin','main')
 git('commit','-m',args.message)
 commit=git('rev-parse','HEAD').decode().strip()
 git('push','origin','HEAD:refs/heads/main')
 git('fetch','origin','main')
 remote=git('rev-parse','origin/main').decode().strip()
 receipt=dict(commit_sha=commit,remote_sha=remote,tree_sha=plan['tree_sha'],repository=plan['repository'],branch='main')
 (ROOT/'.git/taohub-sync/receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
 if remote!=commit:raise RuntimeError('Push accepted, but remote advanced afterwards; preserve local work and reconcile')
 receipt['release']=publish_release(commit)
 (ROOT/'.git/taohub-sync/receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
 return receipt

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('action',choices=['audit','prepare','verify-index','publish']);ap.add_argument('--path',dest='paths',action='append',default=[]);ap.add_argument('--all-reviewed',action='store_true');ap.add_argument('--message');args=ap.parse_args()
 if git('remote','get-url','origin').decode().strip()!=REMOTE:raise RuntimeError('Unexpected origin')
 if git('branch','--show-current').decode().strip()!='main':raise RuntimeError('Use main or review branch policy first')
 if args.action=='audit':print('Publication boundary and credential-pattern checks passed for '+str(len(audit_worktree()))+' files');return
 if args.action=='publish':print(json.dumps(publish(args)));return
 if args.action=='verify-index':plan=index_plan()
 else:plan=prepare(args)
 out=ROOT/'.git/taohub-sync';out.mkdir(exist_ok=True);(out/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
 print(json.dumps(dict(repository=plan['repository'],branch='main',base_sha=plan['base_sha'],tree_sha=plan['tree_sha'],files=len(plan['entries']),bytes=sum(x['size'] for x in plan['entries']),plan='.git/taohub-sync/plan.json')))
if __name__=='__main__':
 try:main()
 except (RuntimeError,subprocess.CalledProcessError,OSError,UnicodeError) as e:sys.exit(str(e))
