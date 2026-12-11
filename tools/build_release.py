#!/usr/bin/env python3
"""Create source-only Release assets from an immutable, reviewed Git commit."""
import argparse,gzip,hashlib,io,json,re,subprocess,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE='work/mheg-review/source'

def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)
def build(ref,tag,out):
 if not re.fullmatch(r'v\d+\.\d+\.\d+(?:[.-][A-Za-z0-9.-]+)?',tag):raise ValueError('Invalid release tag')
 commit=git('rev-parse','--verify',ref+'^{commit}').decode().strip()
 tree=git('rev-parse',commit+':'+SOURCE).decode().strip()
 epoch=git('show','-s','--format=%ct',commit).decode().strip()
 source=git('archive','--format=tar','--mtime=@'+epoch,'--prefix=harbour-tv/',commit+':'+SOURCE)
 # git archive includes only committed source. No working tree/runtime files.
 with tarfile.open(fileobj=io.BytesIO(source)) as archive:
  names=set()
  for member in archive:
   if not(member.isfile() or member.isdir()) or '..' in Path(member.name).parts or not (member.name.startswith('harbour-tv/') or member.name=='harbour-tv' and member.isdir()):
    raise ValueError('Unsupported archive member: '+member.name)
   if member.name.endswith(('.pem','.key','.apk','.mp4','.zip')) or any(p in {'node_modules','__pycache__','data','captures','certs'} for p in Path(member.name).parts):
    raise ValueError('Unexpected private/build asset: '+member.name)
   names.add(member.name)
  required=['install.sh','install-synology.sh','server.py','.env.example','build-media.sh','mheg-build/SOURCE.json','mheg-build/vendor/LICENSE','bml-build/package-lock.json','web/bml-frame.html','web/vendor/hls.LICENSE','THIRD_PARTY.md']
  if any('harbour-tv/'+p not in names for p in required):raise ValueError('Incomplete application source')
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 asset='taohub-'+tag+'.tar.gz'
 destinations=[asset,'install-taohub.sh','SHA256SUMS','release.json']
 if any((out/name).exists() for name in destinations):raise ValueError('Use a fresh output directory; assets are not overwritten')
 with (out/asset).open('wb') as raw:
  with gzip.GzipFile(filename='',mode='wb',fileobj=raw,compresslevel=9,mtime=0) as compressed:compressed.write(source)
 archive_sha=hashlib.sha256((out/asset).read_bytes()).hexdigest()
 template=git('show',commit+':tools/release-install.sh').decode()
 installer=template.replace('@RELEASE_TAG@',tag).replace('@ARCHIVE_SHA256@',archive_sha)
 (out/'install-taohub.sh').write_text(installer);(out/'install-taohub.sh').chmod(0o755)
 metadata={'tag':tag,'commit':commit,'application_tree':tree,'archive':asset,'archive_sha256':archive_sha,'format':'source; local Docker build required','members':len(names)}
 (out/'release.json').write_text(json.dumps(metadata,indent=2)+'\n')
 (out/'SHA256SUMS').write_text(''.join(hashlib.sha256((out/n).read_bytes()).hexdigest()+'  '+n+'\n' for n in [asset,'install-taohub.sh','release.json']))
 return metadata

if __name__=='__main__':
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--ref',default='HEAD');ap.add_argument('--tag',required=True);ap.add_argument('--out',required=True);args=ap.parse_args()
 print(json.dumps(build(args.ref,args.tag,args.out),indent=2))
