import sys,time,json,requests
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'src'))
from device_state import read_private
SITE='https://outreach-tools-blue.vercel.app'
def state(name): return read_private(ROOT/'tests'/name/'device.dat')
def start(path,payload):
    r=requests.post(SITE+path,json=payload,timeout=30)
    assert r.status_code==202,(r.status_code,r.text[:150])
    return r.json()
def wait(path,job):
    starttime=time.monotonic()
    for _ in range(240):
        r=requests.get(SITE+path,params={'job':job},timeout=30)
        data=r.json()
        if not data.get('pending') and data.get('status') not in ('processing','queued'):
            return r.status_code,data,round(time.monotonic()-starttime,2)
        time.sleep(1)
    raise TimeoutError('job not completed')
a,b=state('packaged-a'),state('packaged-b')
assert a['device_id']!=b['device_id'] and a['access_code']!=b['access_code']
output={'two_packaged_identities':True,'clean_machine':False,'tests':[]}
for name,d,profile in [('A',a,'perfectmediax'),('B',b,'peakpotentialwithmrm')]:
    job=start('/api/scan',dict(kind='profile',value=profile,accessCode=d['access_code']))['job']
    status,data,seconds=wait('/api/scan',job)
    result=data.get('result',{})
    output['tests'].append(dict(name='profile-'+name,http=status,seconds=seconds,username=result.get('username'),items=len(result.get('posts',[])),error=data.get('error')))
    print(output['tests'][-1],flush=True)
reel='https://www.instagram.com/reel/DdtsD7JKvlK/'
job=start('/api/transcribe',dict(mode='local',url=reel,accessCode=a['access_code']))['job']
status,data,seconds=wait('/api/transcribe',job)
output['tests'].append(dict(name='standalone-local-transcription',http=status,seconds=seconds,transcript_characters=len(data.get('text','')),error=data.get('error')))
print(output['tests'][-1],flush=True)
job=start('/api/outreach',dict(mode='local',url=reel,accessCode=a['access_code'],wait=False))['job']
status,data,seconds=wait('/api/outreach',job)
output['tests'].append(dict(name='outreach-combined',http=status,seconds=seconds,status=data.get('status'),keys=list(data),errors=data.get('errors')))
print(output['tests'][-1],flush=True)
(ROOT/'tests/live_jobs_results.json').write_text(json.dumps(output,indent=2))
(ROOT/'tests/outreach-example.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
