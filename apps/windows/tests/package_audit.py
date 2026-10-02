from pathlib import Path
import json,hashlib,marshal,types
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parent.parent
package=ROOT/'dist/OutreachMachine'
# This private configuration is read for comparison only. Its values are never printed.
private=ROOT.parent.parent/'archive/legacy/local-reel-transcriber/website_worker.json'
secrets=list(json.loads(private.read_text()).values()) if private.exists() else []
needles=[x.encode() for x in secrets if isinstance(x,str) and len(x)>15]
personal=[str(Path.home()).encode(),str(Path.home()).encode('utf-16le')]
matches=[]; excluded=[]
for path in package.rglob('*'):
    if not path.is_file(): continue
    if path.name in ('website_worker.json','.env','device.dat') or path.suffix in ('.dat','.log') and 'browser' not in str(path): excluded.append(str(path.relative_to(package)))
    content=path.read_bytes()
    if any(x in content for x in needles): matches.append({'file':str(path.relative_to(package)),'kind':'known personal secret'})
    if any(x in content for x in personal): matches.append({'file':str(path.relative_to(package)),'kind':'personal path bytes'})
assert not matches,matches
assert not excluded,excluded
archive=CArchiveReader(str(package/'OutreachMachine.exe'))
filenames=[]
def walk(code):
    if not isinstance(code,types.CodeType): return
    filenames.append(code.co_filename)
    for constant in code.co_consts: walk(constant)
walk(marshal.loads(archive.extract('main')))
pyz=archive.open_embedded_archive('PYZ.pyz')
for name in pyz.toc:
    code=pyz.extract(name)
    walk(code)
assert not any('Bhimanshu' in name or 'OneDrive' in name for name in filenames)
result={'passed':True,'files_scanned':sum(1 for p in package.rglob('*') if p.is_file()),'known_personal_secret_matches':0,'personal_path_byte_matches':0,'personal_python_source_filenames':0,'excluded_user_configuration_files':0,'model_sha256':hashlib.file_digest((package/'_internal/resources/ggml-small.en.bin').open('rb'),'sha256').hexdigest(),'notes':'Allowlisted runtime; test identities and browser sessions excluded. No shared website credentials.'}
(ROOT/'audit/PACKAGE_AUDIT_RESULTS.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
