import os,time,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
destination=Path(os.environ['LOCALAPPDATA'])/'Programs/OutreachMachine-InstallTest'
def run(args):
    completed=subprocess.run([str(x) for x in args],creationflags=subprocess.CREATE_NO_WINDOW,timeout=240)
    assert completed.returncode==0,completed.returncode
run([ROOT.parent.parent/'releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe','/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/DIR='+str(destination),'/TASKS=desktopicon','/LOG='+str(ROOT/'tests/install.log')])
assert (destination/'OutreachMachine.exe').is_file()
assert not (destination/'_internal/resources/ggml-small.en.bin').exists(),'installer duplicated model'
assert (Path(os.environ['LOCALAPPDATA'])/'OutreachMachine/models/ggml-small.en.bin').stat().st_size==487614201
installed_bytes=sum(x.stat().st_size for x in destination.rglob('*') if x.is_file())+487614201
process=subprocess.Popen([str(destination/'OutreachMachine.exe'),'--background'],creationflags=subprocess.CREATE_NO_WINDOW)
data=Path(os.environ['LOCALAPPDATA'])/'OutreachMachine'
for _ in range(60):
    try:
        status=json.loads((data/'runtime-status.json').read_text())
        if status['connection']=='Connected': break
    except (OSError,ValueError): pass
    time.sleep(1)
else: raise RuntimeError('installed app did not connect')
run([destination/'unins000.exe','/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/LOG='+str(ROOT/'tests/uninstall.log')])
process.wait(timeout=20)
assert not (destination/'OutreachMachine.exe').exists()
assert not list(destination.rglob('*.dll')) and not list(destination.rglob('*.pyd')),'uninstall left locked runtime files'
assert (data/'models/ggml-small.en.bin').exists(),'documented model cache not preserved'
result={'passed':True,'clean_machine':False,'installed_bytes_including_model':installed_bytes,'checks':['Installer completed without admin','Installed app connected to production website','Installer uses app-data model without duplicate seed','Uninstall while running stops application','Executable removed and model cache deliberately preserved']}
(ROOT/'tests/installer_results.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
