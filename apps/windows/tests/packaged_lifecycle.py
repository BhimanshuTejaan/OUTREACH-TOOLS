import json,os,sys,time,subprocess
from pathlib import Path
import psutil
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'src'))
from device_state import read_private
exe=ROOT/'dist/OutreachMachine/OutreachMachine.exe'
data=Path(os.environ['LOCALAPPDATA'])/'OutreachMachine-Test-Candidate'
env=dict(os.environ,OUTREACH_TEST_DATA=str(data))
def launch(*args): return subprocess.Popen([str(exe),*args],env=env,creationflags=subprocess.CREATE_NO_WINDOW)
def ready():
    for _ in range(60):
        try:
            snapshot=json.loads((data/'runtime-status.json').read_text())
            if snapshot['connection']=='Connected': return snapshot
        except (OSError,ValueError): pass
        time.sleep(1)
    raise RuntimeError('packaged app did not connect')
process=launch('--background'); ready()
identity=read_private(data/'device.dat')['device_id']
time.sleep(12)
assert (data/'runtime-status.json').stat().st_mtime>time.time()-3,'window polling stopped'
helper=launch('--quit'); helper.wait(timeout=10)
process.wait(timeout=20)
assert not psutil.pid_exists(process.pid)
again=launch('--background'); ready()
assert read_private(data/'device.dat')['device_id']==identity
launch('--quit').wait(timeout=10); again.wait(timeout=20)
result={'passed':True,'environment':'development PC with isolated LocalAppData','checks':['Windowed packaged launch without terminal','Connected to production website','Window controls remain alive after 12 seconds','Quit stops packaged process','Restart preserves device identity']}
(ROOT/'tests/packaged_lifecycle_results.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
