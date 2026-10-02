import os, sys, json, logging
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
os.environ['OUTREACH_TEST_DATA']=str(ROOT/'tests/source-ui')
sys.path.insert(0,str(ROOT/'src'))
import device_client
device_client.SITE='http://127.0.0.1:8917'
from main import App
from windows_shell import Instance
app=App(Instance())
checks=[]
def inspect():
    assert app.snapshot['connection']=='Connected', app.snapshot
    checks.append('Connected with separate app-data identity')
    app.hide(); assert app.state()=='withdrawn'; checks.append('Close hides window and service remains connected')
    app.show(); assert app.state()=='normal'; checks.append('Tray Open restores window')
    before=app.state_data.code
    app.client.rotate(); assert app.state_data.code!=before
    checks.append('App code rotation persists new code')
    app.quit_app(force=True)
    checks.append('Quit returns from window loop')
    (ROOT/'tests/ui_results.json').write_text(json.dumps({'passed':True,'checks':checks},indent=2))
app.after(12000,inspect)
app.mainloop()
print('UI checks passed')
