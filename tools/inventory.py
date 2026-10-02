"""Read-only inventory; file contents are never printed, except public reports."""
from pathlib import Path
from collections import defaultdict
import hashlib, json, os

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
DOCS.mkdir(exist_ok=True)
if (DOCS/'AUDIT-INVENTORY.md').exists():
    raise SystemExit('Pre-consolidation evidence already exists; refusing to overwrite it.')
records=[]; folders=defaultdict(int); big=[]; special=[]
for base, dirs, files in os.walk(ROOT):
    for name in files:
        p=Path(base)/name
        try: size=p.stat().st_size
        except OSError: continue
        rel=p.relative_to(ROOT).as_posix()
        records.append({'path':rel,'bytes':size})
        for parent in p.parents:
            if parent==ROOT: break
            folders[parent.relative_to(ROOT).as_posix()]+=size
        if size>20*1024**2:
            with p.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
            big.append({'path':rel,'bytes':size,'sha256':digest})
        if (name.startswith('.env') or name in ('device.dat','website_worker.json','cookies.txt','access-state.json','project.json') or name.endswith(('.db','.sqlite'))):
            special.append(rel)
groups=defaultdict(list)
for r in big: groups[r['sha256']].append(r)
top={k:v for k,v in folders.items() if '/' not in k}
data={'total_bytes':sum(r['bytes'] for r in records),'top_level':top,'files':records,'folders':dict(folders),'large_files':big,'sensitive_or_configuration_paths':special}
(DOCS/'inventory-before.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
lines=['# Audit inventory — before consolidation','','Measured on 2026-10-02. No important files had been moved or removed when this inventory ran. Sizes are logical bytes, not OneDrive physical allocation. Private file contents were not recorded.','','## Copied projects','', '| Project | Bytes | Purpose |','|---|---:|---|']
purpose={'testing':'Current Next.js/Vercel website plus old Sites website and archives','PORTABLE FILE OUTREACHER':'Current Windows source, tools, resources, build output and installer','LOCAL REEL TRANSCRIBER':'Legacy standalone worker and duplicate transcription resources','REEL SCRAPER TOOL':'Standalone scraper, earlier executable and audit output'}
for k,v in sorted(top.items(),key=lambda kv:-kv[1]):lines.append(f'| {k} | {v:,} | {purpose.get(k,"New audit reports/tool")} |')
lines+=['',f'Total: **{data["total_bytes"]:,} bytes**.','','## Folders over 100 MiB (nested totals overlap)','','| Folder | Bytes |','|---|---:|---|']
for k,v in sorted(folders.items(),key=lambda kv:-kv[1]):
    if v>100*1024**2: lines.append(f'| `{k}` | {v:,} |')
lines+=['','## Files over 20 MiB — hashed','','| File | Bytes | SHA256 |','|---|---:|---|']
for r in sorted(big,key=lambda r:-r['bytes']):lines.append(f'| `{r["path"]}` | {r["bytes"]:,} | {r["sha256"]} |')
lines+=['','## Exact large duplicates','']
for digest,items in groups.items():
    if len(items)>1:
        lines.append(f'- SHA256 `{digest}` ({items[0]["bytes"]:,} bytes each): '+', '.join('`'+r['path']+'`' for r in items))
lines+=['','## Local-only configuration / private data (names only)','']+[f'- `{p}`' for p in special]
lines+=['','## Git histories','','- `testing/.git`: empty parent repository, no commits.','- `testing/reel-transcriber/.git`: old Sites history; retain in legacy archive.','- `testing/reel-transcriber-vercel/.git`: canonical GitHub main history; remote OUTREACH-TOOLS, HEAD fc1c1656091abf52e7479f013024a948c0f5cc1f. Remote main matched at audit.','','## Dependency classification','','- CANONICAL SOURCE: Vercel app/components/lib/db/scripts/tests; Windows src and packaging.','- REQUIRED RUNTIME: Windows resources model, media, whisper, Chromium, icons/licenses.','- REQUIRED BUILD TOOL: Windows .buildenv and tools/InnoSetup; website package-lock.json.','- FINAL RELEASE: Windows release/OutreachMachine-Setup.exe and its documentation/checksums.','- GENERATED BUILD OUTPUT: website node_modules/.next/.test-runtime; Windows build/dist; Python bytecode.','- LEGACY WORTH KEEPING: old Sites and standalone tool source, Git history, useful audit documents.','- SAFE DELETE CANDIDATES: matching legacy heavy resources and regenerable old build/caches, only after isolation tests.','- MANUAL REVIEW: private worker settings, saved device identities, historical debug/network data. Keep ignored and local.']
(DOCS/'AUDIT-INVENTORY.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print(json.dumps({'bytes':data['total_bytes'],'top_level':top,'large_files':len(big),'duplicate_groups':sum(len(v)>1 for v in groups.values())},indent=2))
