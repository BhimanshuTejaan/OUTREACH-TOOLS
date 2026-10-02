from pathlib import Path
import hashlib,json,zipfile,sys
root=Path(__file__).resolve().parent.parent
release=root.parent.parent/'releases/windows/0.1.0-rc1'; app=root/'dist/OutreachMachine'
if '--portable' in sys.argv or '--zip-only' in sys.argv:
    with zipfile.ZipFile(release/'OutreachMachine-Portable.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in app.rglob('*'):
            if path.is_file(): archive.write(path, 'OutreachMachine/'+path.relative_to(app).as_posix())
        for name in ('README.txt','VERSION.txt','CLEAN-MACHINE-TEST.txt'):
            archive.write(release/name,'OutreachMachine/'+name)
if '--zip-only' in sys.argv:
    print('Portable zip created')
    sys.exit(0)
sizes={}
checks=[]
for name in ('OutreachMachine-Setup.exe','OutreachMachine-Portable.zip'):
    path=release/name
    if not path.exists(): continue
    digest=hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
    checks.append(digest+'  '+name); sizes[name]=path.stat().st_size
sizes['model_bytes']=(root/'resources/ggml-small.en.bin').stat().st_size
if app.exists():
    sizes['packaged_app_uncompressed_bytes']=sum(x.stat().st_size for x in app.rglob('*') if x.is_file())
sizes['unpacked_build_present']=app.exists()
tested=root/'tests/installer_results.json'
if tested.exists(): sizes['installer_installed_bytes']=json.loads(tested.read_text())['installed_bytes_including_model']
if (release/'OutreachMachine-Portable.zip').exists():
    sizes['portable_first_setup_model_copy_bytes']=sizes['model_bytes']
(release/'checksums.txt').write_text('\n'.join(checks)+'\n')
(release/'sizes.json').write_text(json.dumps(sizes,indent=2))
print(json.dumps(sizes,indent=2))
