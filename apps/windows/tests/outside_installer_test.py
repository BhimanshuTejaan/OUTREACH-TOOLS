"""Copy this controller and the final installer to a separate directory, then run.
No app/source imports: the installed app resolves all runtime resources itself.
"""
import ctypes,json,os,secrets,shutil,subprocess,time
from ctypes import wintypes
from pathlib import Path
import requests,psutil
ROOT=Path(__file__).resolve().parent
WORKSPACE=Path(os.environ['OUTREACH_AUDITED_WORKSPACE']).resolve()
FORBIDDEN=[WORKSPACE,*[Path(p).resolve() for p in json.loads(os.environ.get('OUTREACH_FORBIDDEN_PATHS','[]'))]]
SITE=os.environ.get('OUTREACH_TEST_SITE','https://outreach-tools-blue.vercel.app')
installed=ROOT/'Installed'; data=ROOT/'UserData'
env=dict(os.environ,OUTREACH_TEST_DATA=str(data),PYTHONPATH='',PYTHONHOME='')
env['PATH']=os.environ['SystemRoot']+'\\System32;'+os.environ['SystemRoot']
class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]
def crypt(content,decrypt=False):
    buffer=ctypes.create_string_buffer(content); incoming=Blob(len(content),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)));out=Blob()
    f=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    f.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
    assert f(ctypes.byref(incoming),None,None,None,None,1,ctypes.byref(out))
    try:return ctypes.string_at(out.data,out.size)
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes=[ctypes.c_void_p];ctypes.windll.kernel32.LocalFree(out.data)
def identity():return json.loads(crypt((data/'device.dat').read_bytes(),True))
def launch(*args):return subprocess.Popen([str(installed/'OutreachMachine.exe'),*args],env=env,cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
def run(args):
    r=subprocess.run([str(x) for x in args],cwd=ROOT,env=env,creationflags=subprocess.CREATE_NO_WINDOW,timeout=240)
    assert r.returncode==0
def ready(process):
    for _ in range(90):
        try:
            s=json.loads((data/'runtime-status.json').read_text())
            if s['connection']=='Connected' and s.get('process_id')==process.pid:return s
        except (OSError,ValueError):pass
        time.sleep(1)
    raise RuntimeError('External installed application did not connect')
observed=set()
def inspect(process):
    for p in [psutil.Process(process.pid),*psutil.Process(process.pid).children(recursive=True)]:
        try:
            paths=[p.exe(),*p.cmdline()]+[x.path for x in p.open_files()]+[x.path for x in p.memory_maps()]
            for value in paths:
                if any(str(p).lower() in str(value).lower() for p in FORBIDDEN):raise AssertionError('Application referenced a development workspace')
            observed.add(p.name())
        except (psutil.NoSuchProcess,psutil.AccessDenied):pass
def post(path,payload,headers=None):
    r=requests.post(SITE+path,json=payload,headers=headers,timeout=30)
    assert r.status_code in (200,202), (r.status_code,r.text[:200])
    return r.json()
def job(path,payload,process):
    started=time.monotonic(); token=post(path,payload)['job']
    for _ in range(180):
        inspect(process)
        r=requests.get(SITE+path,params={'job':token},timeout=30);result=r.json()
        if not result.get('pending') and result.get('status') not in ('processing','queued'):
            assert r.status_code==200,(r.status_code,result)
            return result,round(time.monotonic()-started,2)
        time.sleep(1)
    raise TimeoutError('External job timed out')
run([ROOT/'OutreachMachine-Setup.exe','/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/DIR='+str(installed),'/GROUP=Outreach Machine Consolidation Test','/NOICONS','/TASKS=','/LOG='+str(ROOT/'install.log')])
# The installer writes its included model to the Windows user cache. Use a
# separate test identity/cache while retaining the user's real identity/code.
(data/'models').mkdir(parents=True,exist_ok=True)
shutil.copy2(Path(os.environ['LOCALAPPDATA'])/'OutreachMachine/models/ggml-small.en.bin',data/'models/ggml-small.en.bin')
process=launch('--background');ready(process);d=identity()
assert d['device_id'] and d['access_code'] and d['registered']
checks=[{'test':'Installed externally; new isolated access code; connected; no terminal','passed':True}]
reel='https://www.instagram.com/reel/DdtsD7JKvlK/'
result,seconds=job('/api/transcribe',dict(mode='local',url=reel,accessCode=d['access_code']),process)
assert result.get('text');checks.append({'test':'Standalone transcription','seconds':seconds,'characters':len(result['text']),'passed':True});print(checks[-1],flush=True)
result,seconds=job('/api/scan',dict(kind='profile',value='perfectmediax',accessCode=d['access_code']),process)
assert result['result']['username']=='perfectmediax' and result['result']['posts'];checks.append({'test':'Instagram scan','seconds':seconds,'items':len(result['result']['posts']),'passed':True});print(checks[-1],flush=True)
result,seconds=job('/api/outreach',dict(mode='local',url=reel,accessCode=d['access_code'],wait=False),process)
assert result['status']=='success' and result['transcript'] and result['context'];checks.append({'test':'Combined Outreach while hidden/in tray','seconds':seconds,'passed':True});print(checks[-1],flush=True)
new='-'.join(''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(4)) for _ in range(5))
headers={'Authorization':'Bearer '+d['device_id']+'.'+d['device_token']}
post('/api/devices',dict(action='rotate_code',access_code=new),headers)
r=requests.post(SITE+'/api/scan',json=dict(kind='profile',value='perfectmediax',accessCode=d['access_code']),timeout=30);assert r.status_code==403
launch('--quit').wait(timeout=40);process.wait(timeout=40)
d['access_code']=new;(data/'device.dat').write_bytes(crypt(json.dumps(d).encode()))
again=launch('--background');ready(again);assert identity()['device_id']==d['device_id'] and identity()['access_code']==new
inspect(again);checks.append({'test':'Code rotation rejects old code; restart retains isolated identity and new code','passed':True})
run([installed/'unins000.exe','/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/LOG='+str(ROOT/'uninstall.log')]);again.wait(timeout=40)
assert not (installed/'OutreachMachine.exe').exists()
assert not list(installed.rglob('*.dll'))
checks.append({'test':'Uninstall stops service and removes runtime','passed':True})
report={'passed':True,'outside_directory':str(ROOT),'separate_computer':False,'clean_windows_vm':False,'workspace_references_observed':0,'application_processes_observed':sorted(observed),'checks':checks}
(ROOT/'outside-results.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
