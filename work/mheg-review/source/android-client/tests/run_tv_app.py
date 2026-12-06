"""Real web scripts + packaged TV adapter in Chrome, with isolated failed API mocks."""
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

client = Path(__file__).resolve().parents[1]
web = client.parent / 'web'
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(web),**kwargs)
    def log_message(self,*args): pass
    def do_GET(self):
        path=self.path.split('?',1)[0]
        if path.startswith('/api/'):
            self.send_response(503);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{"error":"Isolated TV UI fixture: no upstream"}');return
        if path in ('/','/tv-adapter.js','/tv-check.js'):
            if path=='/':
                body=(web/'index.html').read_bytes().replace(b'</body>',b'<script src="/tv-check.js" defer></script></body>');mime='text/html'
            else:
                body=(client/('assets/tv.js' if path=='/tv-adapter.js' else 'tests/tv_app_check.js')).read_bytes();mime='text/javascript'
            self.send_response(200);self.send_header('Content-Type',mime);self.end_headers();self.wfile.write(body);return
        super().do_GET()
    def do_POST(self):
        self.send_response(503);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(b'{"error":"No upstream in fixture"}')
chrome=os.environ.get('CHROME_BIN') or shutil.which('google-chrome') or shutil.which('chromium')
if not chrome: raise SystemExit('SKIP: Chrome unavailable')
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    p=subprocess.run([chrome,'--headless','--no-sandbox','--disable-gpu','--window-size=1280,720','--dump-dom','--virtual-time-budget=4000',f'http://127.0.0.1:{server.server_port}/'],capture_output=True,text=True,timeout=30,check=True)
    matches=re.findall(r'<pre id="result">(.*?)</pre>',p.stdout)
    assert matches,'Actual application fixture did not finish'
    result=json.loads(html.unescape(matches[-1]));assert not result['errors'],result
    print(f"Actual TaoHub web/runtime adapter: {result['checks']} assertions passed")
finally:
    server.shutdown();server.server_close()
