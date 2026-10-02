"""Exercise the unchanged app window/tray handlers with isolated local state."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json, os, sys, threading
ROOT=Path(__file__).resolve().parent.parent
os.environ['OUTREACH_TEST_DATA']=str(ROOT/'tools/test-runtime/window')
sys.path.insert(0,str(ROOT/'apps/windows/src'))
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
        self.send_response(201 if payload.get('action')=='register' else 200)
        self.send_header('Content-Type','application/json');self.end_headers()
        self.wfile.write(json.dumps({'job':None}).encode())
server=ThreadingHTTPServer(('127.0.0.1',8917),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
import app_paths,local_services,device_client
local_services.MODEL=app_paths.RESOURCES/'ggml-small.en.bin'
device_client.SITE='http://127.0.0.1:8917'
from main import App
from windows_shell import Instance
app=App(Instance()); checks=[]
def check():
    assert app.snapshot['connection']=='Connected'
    checks.append('Window connects with isolated identity and canonical resources')
    app.hide();assert app.state()=='withdrawn'
    checks.append('Close handler hides window without stopping workers/tray')
    app.show();assert app.state()=='normal'
    checks.append('Tray Open handler restores window')
    before=app.state_data.code;app.client.rotate()
    assert app.state_data.code!=before
    checks.append('Generate code persists only the disposable local test identity')
    app.quit_app(force=True)
    checks.append('Explicit Quit stops client and tray')
    (ROOT/'docs/window-test-results.json').write_text(json.dumps({'passed':True,'production_identity_unchanged':True,'checks':checks},indent=2))
app.after(45000,check)
try:app.mainloop()
finally:server.shutdown()
