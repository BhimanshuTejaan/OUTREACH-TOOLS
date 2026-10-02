"""Fail before publishing private files, known credential values or heavy binaries."""
from pathlib import Path
import json,re,subprocess
ROOT=Path(__file__).resolve().parent.parent
files=subprocess.check_output(['git','diff','--cached','--name-only','--diff-filter=ACMR'],cwd=ROOT,text=True).splitlines()
needles=[]
for p in [ROOT/'apps/website/.env.local',ROOT/'archive/legacy/local-reel-transcriber/website_worker.json']:
    if not p.exists():continue
    if p.suffix=='.json': values=json.loads(p.read_text()).values()
    else:values=[line.split('=',1)[1].strip().strip('"\'') for line in p.read_text().splitlines() if '=' in line and not line.startswith('#')]
    needles.extend(v.encode() for v in values if isinstance(v,str) and len(v)>15)
problems=[]
for name in files:
    p=ROOT/name
    if not p.is_file():continue
    if (p.name.startswith('.env') and p.name!='.env.example') or p.name in ('device.dat','website_worker.json','access-state.json') or 'migration-private/' in name or name.startswith('archive/'):
        problems.append({'file':name,'reason':'private/archive file staged'})
    if p.stat().st_size>20*1024**2:problems.append({'file':name,'reason':'heavy binary staged'})
    content=p.read_bytes()
    if any(v in content for v in needles):problems.append({'file':name,'reason':'known local credential/config value'})
    if re.search(rb'(?:apify_api_[A-Za-z0-9]{20,}|eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.)',content):problems.append({'file':name,'reason':'token-like literal'})
report={'passed':not problems,'files_checked':len(files),'secrets_printed':False,'problems':problems}
(ROOT/'docs/STAGED-SECURITY-AUDIT.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
if problems:raise SystemExit(1)
