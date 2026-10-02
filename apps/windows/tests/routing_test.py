"""Two disposable identities; run only against the isolated local database."""
import json, secrets, uuid, requests
from pathlib import Path
BASE = 'http://127.0.0.1:8917'
checks = []
def call(path, payload, identity=None, expected=200):
    headers = {'Authorization': 'Bearer '+identity['device_id']+'.'+identity['device_token']} if identity else {}
    response = requests.post(BASE+path,json=payload,headers=headers,timeout=20)
    assert response.status_code == expected, (path,response.status_code,response.text[:200])
    return response.json()
def identity():
    return dict(device_id=str(uuid.uuid4()),device_token=secrets.token_urlsafe(32),access_code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(20)),app_version='test')
a,b=identity(),identity()
for d in (a,b):
    call('/api/devices',dict(action='register',**d),expected=201)
    call('/api/devices',dict(action='heartbeat',ready=True),d)
checks.append('Two unique identities registered and online')
for channel in ('scan','transcribe'):
    path='/api/scan' if channel=='scan' else '/api/transcribe'
    jobs=[]
    for d in (a,b):
        payload=dict(kind='profile',value='perfectmediax',accessCode=d['access_code']) if channel=='scan' else dict(mode='local',url='https://www.instagram.com/reel/ABC123/',accessCode=d['access_code'])
        jobs.append(call(path,payload,expected=202)['job'].removeprefix('local.'))
    for index,d in enumerate((a,b)):
        job=call('/api/device-worker',dict(action='claim',channel=channel),d)['job']
        assert job['id']==jobs[index]
        assert call('/api/device-worker',dict(action='claim',channel=channel),d)['job'] is None
        payload=dict(action='finish',channel=channel,id=jobs[1-index],text='test',result={'test':True})
        call('/api/device-worker',payload,d,expected=409)
        payload['id']=jobs[index]
        call('/api/device-worker',payload,d)
    checks.append(channel+': own jobs only; other device cannot claim or finish')
old=a['access_code']; a['access_code']=identity()['access_code']
call('/api/devices',dict(action='rotate_code',access_code=a['access_code']),a)
call('/api/scan',dict(kind='profile',value='perfectmediax',accessCode=old),expected=403)
call('/api/scan',dict(kind='profile',value='perfectmediax',accessCode=a['access_code']),expected=202)
checks.append('Rotation rejects old code immediately; new code accepted')
call('/api/devices',dict(action='disconnect'),a)
call('/api/scan',dict(kind='profile',value='perfectmediax',accessCode=a['access_code']),expected=409)
checks.append('Offline laptop returns clear rejection')
bad=dict(b,device_token=secrets.token_urlsafe(32))
call('/api/device-worker',dict(action='claim',channel='scan'),bad,expected=401)
call('/api/device-worker',dict(action='unsupported',channel='scan'),b,expected=422)
checks.append('Invalid token and unsupported operation rejected')
Path(__file__).with_name('routing_results.json').write_text(json.dumps({'passed':True,'environment':'isolated local D1','checks':checks},indent=2))
print('\n'.join(checks))
