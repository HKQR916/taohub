"""Real DOM layout and text-track switching; localhost synthetic data only."""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import threading,tempfile,subprocess,json,re,sys
app=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(app/'web'),**kwargs)
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=='/fixture':
            body=(app/'tests'/('profile_switch.html' if '--profiles' in sys.argv else 'translation_position_ui.html' if '--settings' in sys.argv else 'arib_presentation.html')).read_bytes();
            if '--settings' in sys.argv:
                index=(app/'web/index.html').read_text();start=index.index('<dialog id="translation-dialog"');stop=index.index('</dialog>',start)+len('</dialog>');body=body.replace(b'<!--DIALOG-->',index[start:stop].encode())
            if '--profiles' in sys.argv:
                index=(app/'web/index.html').read_text();start=index.index('<nav id="sidebar"');stop=index.index('</nav>',start)+len('</nav>');body=body.replace(b'<!--SIDEBAR-->',index[start:stop].encode())
            self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        else:super().do_GET()
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    with tempfile.TemporaryDirectory(prefix='taohub-arib-browser-') as profile:
        result=subprocess.run(['google-chrome','--headless','--no-sandbox','--disable-gpu','--disable-dev-shm-usage','--user-data-dir='+profile,'--virtual-time-budget=6000','--dump-dom',f'http://127.0.0.1:{server.server_port}/fixture'],capture_output=True,text=True,timeout=30)
        (Path('/tmp/taohub-arib-dom.html')).write_text(result.stdout)
        import html
        match=re.search(r'<pre id="'+('result' if '--profiles' in sys.argv or '--settings' in sys.argv else 'arib-result')+r'">(.*?)</pre>',result.stdout,re.S)
        if not match:raise SystemExit('Browser fixture did not finish: '+result.stderr[-300:])
        raw=html.unescape(match[1]);
        if not raw.lstrip().startswith('['):raise SystemExit('Unexpected browser output: '+raw[:400])
        results=json.loads(raw);failures=[r for r in results if not r['pass']]
        print('Profile UI switch:' if '--profiles' in sys.argv else 'ARIB browser geometry/clock/track:',len(results),'checks;',len(failures),'failed')
        for item in failures:print(item['name'])
        if failures:raise SystemExit(1)
finally:server.shutdown();server.server_close()
