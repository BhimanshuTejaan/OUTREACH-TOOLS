from pathlib import Path
import os,json,hashlib
ROOT=Path(__file__).resolve().parent.parent
before=json.loads((ROOT/'docs/inventory-before.json').read_text())
baseline=sum(before['top_level'][n] for n in ('LOCAL REEL TRANSCRIBER','PORTABLE FILE OUTREACHER','REEL SCRAPER TOOL','testing'))
def measure():
    totals={}
    for child in ROOT.iterdir():
        if child.is_dir():
            totals[child.name]=sum(p.stat().st_size for p in child.rglob('*') if p.is_file())
        else:totals.setdefault('(root files)',0);totals['(root files)']+=child.stat().st_size
    return totals
release=ROOT/'releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe'
deleted=json.loads((ROOT/'docs/cleanup-deletions.json').read_text())
resources=ROOT/'apps/windows/resources'
manifest=[]
for p in resources.rglob('*'):
    if p.is_file():
        with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        manifest.append({'path':p.relative_to(resources).as_posix(),'bytes':p.stat().st_size,'sha256':digest})
(ROOT/'docs/RUNTIME-MANIFEST.json').write_text(json.dumps(manifest,indent=2))
for old in before['large_files']:
    if old['path'].startswith('PORTABLE FILE OUTREACHER/resources/'):
        rel=old['path'].removeprefix('PORTABLE FILE OUTREACHER/resources/')
        assert next(r for r in manifest if r['path']==rel)['sha256']==old['sha256']
sections=['# Cleanup report','','Measured logical bytes on 2026-10-02. The original four copied projects totalled **'+f'{baseline:,}'+' bytes**. Audit-inventory includes the initial 4,519-byte audit helper in addition to those four projects.','','## What made the copied project large','','The current Windows source resources, its unpacked dist resource copies, compressed installer, two website dependency trees, standalone scanner builds/executables and duplicate standalone model made up most of the 6.12 GB. No folder was deleted solely because of its name.','','## Verified removal manifest','','| Path | Bytes removed | Reason |','|---|---:|---|']
for row in deleted:sections.append(f'| `{row["Path"]}` | {int(row["Bytes"]):,} | {row["Reason"]} |')
sections+=['','These removal bytes include temporary builds created during consolidation; net before/after savings are measured separately below.','','## Duplicate details','','- Model SHA256 c6138d6d58ecc8322097e0f987c32f1be8bb0a18532a3f88f734d1bbf9c41e5d: standalone source duplicate and old dist duplicate removed; new verification dist also removed after installer validation. One canonical source model remains; compressed installer model is required.','- Chromium: old and verification dist browser trees removed; large-file hashes match canonical resources. Canonical Chromium is retained.','- FFmpeg/runtime: old and verification dist copies removed; matching DLL hashes are in AUDIT-INVENTORY.md. Canonical source resources and required .buildenv Playwright/Python build dependencies remain.','- Old Sites node_modules and standalone scanner build/dist removed; source, lockfiles, spec, history and useful tests retained.','- Old installer duplicate removed from review only after matching it to the untouched original installer; the new final installer remains.','','## Keep during development','','- apps/website/node_modules and .next: a single current dependency/build set, convenient for local work; ignored/reproducible.','- apps/windows/.buildenv and tools/InnoSetup: build tools, retained; not installed runtime.','- apps/windows/resources: canonical model/browser/media/Whisper/icon/licenses, retained intact.','- Source, packaging, tests, history, installer, docs and private environment/data, retained.','','## Legacy/review','','Old Sites Git history/source, standalone tool source and uncertain old scan/debug/private data remain in ignored archive/legacy. No uncertain material was erased. Holding area archive/_to-delete is now empty. Old original folders outside master remain preserved. See EXTERNAL-REFERENCES.md for two legacy startup links that still need review.','','## Release','','Only installer, no portable ZIP. File: `releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe`. Size: '+f'{release.stat().st_size:,}'+' bytes. Exact checksum is in the versioned checksums.txt.','','## After cleanup size snapshot','','| Top-level | Bytes |','|---|---:|']
prefix='\n'.join(sections)
for _ in range(3):
    totals=measure();total=sum(totals.values())
    text=prefix+'\n'+'\n'.join(f'| `{k}` | {v:,} |' for k,v in sorted(totals.items(),key=lambda x:-x[1]))
    text+=f'\n\nBEFORE: {baseline:,} bytes\n\nAFTER: {total:,} bytes\n\nNET SPACE SAVED: {baseline-total:,} bytes\n\nThe .git/docs totals can increase slightly with final report commits. Generated build/dist can be recreated with tools/build-windows.ps1. macOS was not started.\n'
    (ROOT/'docs/CLEANUP-REPORT.md').write_text(text,encoding='utf-8')
    (ROOT/'docs/size-after.json').write_text(json.dumps({'before_bytes':baseline,'after_bytes':total,'net_saved_bytes':baseline-total,'top_level':totals,'release_bytes':release.stat().st_size},indent=2))
print(json.dumps({'before_bytes':baseline,'after_bytes':total,'net_saved_bytes':baseline-total,'top_level':totals,'release_bytes':release.stat().st_size,'canonical_resource_files_verified':len(manifest)},indent=2))
