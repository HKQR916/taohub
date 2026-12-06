"""Local synthetic DOM/user-gesture handoff; native protocols are intercepted."""
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
import threading,tempfile,subprocess,re,json,html
root=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*args,**kw):super().__init__(*args,directory=str(root),**kw)
 def log_message(self,*args):pass
s=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=s.serve_forever,daemon=True).start()
try:
 with tempfile.TemporaryDirectory(prefix='taohub-vlc-browser-') as d:
  r=subprocess.run(['google-chrome','--headless','--no-sandbox','--disable-gpu','--disable-dev-shm-usage','--user-data-dir='+d,'--virtual-time-budget=4000','--dump-dom',f'http://127.0.0.1:{s.server_port}/tests/vlc.html'],capture_output=True,text=True,timeout=25)
  match=re.search(r'<pre id="result">(.*?)</pre>',r.stdout,re.S);assert match,'Browser did not finish'
  value=json.loads(html.unescape(match[1]));assert 'error' not in value and not value['failures'],value
  print('Chrome VLC handoff:',value['checks'],'checks passed')
finally:s.shutdown();s.server_close()
