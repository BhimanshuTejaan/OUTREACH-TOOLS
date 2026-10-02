import json,sys,requests
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'src'))
from device_state import read_private,write_private,new_code
SITE='https://outreach-tools-blue.vercel.app'
path=ROOT/'tests/packaged-a/device.dat'
d=read_private(path); old=d['access_code']; updated=new_code()
headers={'Authorization':'Bearer '+d['device_id']+'.'+d['device_token']}
r=requests.post(SITE+'/api/devices',json={'action':'rotate_code','access_code':updated},headers=headers,timeout=20)
assert r.status_code==200
d['access_code']=updated;write_private(path,d)
for code,expected in ((old,403),(updated,409)):
    r=requests.post(SITE+'/api/scan',json={'kind':'profile','value':'perfectmediax','accessCode':code},timeout=20)
    assert r.status_code==expected,(r.status_code,r.text)
result={'passed':True,'old_code_rejected':True,'new_code_resolves_to_its_offline_device':True,'encrypted_local_state_updated':True}
(ROOT/'tests/rotation_live_results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
