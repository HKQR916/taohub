#!/bin/sh
# Managed by TaoHub VLC. Per-user setup only; run on the viewing computer.
set -eu
python3 - "$@" <<'PY'
import os,sys,shutil,subprocess
from pathlib import Path
if not sys.platform.startswith('linux'):raise SystemExit('Use the installer for your operating system.')
base=Path.home()/'.local/share/taohub-vlc';handler=base/'launcher.py'
entry=Path.home()/'.local/share/applications/taohub-vlc.desktop'
marker='# Managed by TaoHub VLC'
for p in (handler,entry):
 if p.exists() and marker not in p.read_text():raise SystemExit('An unrelated file occupies the setup path; nothing changed.')
if sys.argv[1:]==['--uninstall']:
 for p in (handler,entry):p.unlink(missing_ok=True)
 print('TaoHub VLC launcher removed. VLC itself was not changed.');raise SystemExit
if sys.argv[1:]:raise SystemExit('Usage: bash linux.sh [--uninstall]')
if not shutil.which('vlc') or not shutil.which('xdg-mime'):raise SystemExit('Install VLC, Python 3 and xdg-utils first.')
base.mkdir(parents=True,exist_ok=True);entry.parent.mkdir(parents=True,exist_ok=True)
handler.write_text('''# Managed by TaoHub VLC
import base64,re,shutil,subprocess,sys
from urllib.parse import urlsplit

def stream_url(uri):
 if not isinstance(uri,str) or len(uri)>8192 or not re.fullmatch(r'taohub-vlc://open/[A-Za-z0-9_-]+',uri):raise ValueError('Invalid launch link')
 payload=uri.rsplit('/',1)[1];url=base64.b64decode(payload+'='*(-len(payload)%4),altchars=b'-_',validate=True).decode('ascii')
 if not re.fullmatch(r'https?://[A-Za-z0-9._:\\[\\]-]+/(?:tvh/[a-f0-9]{32}/)?(?:hls/[a-f0-9]{32}/[a-f0-9]{48}/(?:master|index)\\.m3u8|ts/[a-f0-9]{32}/[a-f0-9]{48}/stream\\.ts)',url):raise ValueError('Invalid TaoHub stream')
 parsed=urlsplit(url)
 if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.port is not None and not 1<=parsed.port<=65535:raise ValueError('Invalid stream address')
 return url

if __name__=='__main__':
 try:
  if len(sys.argv)!=2:raise ValueError('One launch link is required')
  url=stream_url(sys.argv[1]);vlc=shutil.which('vlc')
  if not vlc:raise ValueError('VLC is not installed')
  subprocess.Popen([vlc,'--',url],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
 except (ValueError,UnicodeError):raise SystemExit('Invalid TaoHub VLC link or missing VLC.')
''')
handler.chmod(0o700)
def quote(value):return '"'+str(value).replace('\\','\\\\').replace('"','\\"').replace('`','\\`').replace('$','\\$').replace('%','%%')+'"'
entry.write_text(marker+'\n[Desktop Entry]\nType=Application\nName=TaoHub VLC\nNoDisplay=true\nTerminal=false\nExec='+quote(sys.executable)+' '+quote(handler)+' %u\nMimeType=x-scheme-handler/taohub-vlc;\n')
subprocess.run(['xdg-mime','default',entry.name,'x-scheme-handler/taohub-vlc'],check=True)
print('Installed for this user. Return to TaoHub and choose Open in VLC.')
PY
