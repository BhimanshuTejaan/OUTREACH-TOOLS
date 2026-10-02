from pathlib import Path
root = Path(SPECPATH).parent
resources = root / 'resources'
master = root.parent.parent
data = []
for folder in ('media', 'whisper', 'licenses'):
    data.append((str(resources / folder), 'resources/'+folder))
browser = next((resources/'browser').glob('chromium-*'))
data.append((str(browser), 'resources/browser/'+browser.name))
for filename in ('OutreachMachine.ico', 'ggml-small.en.bin'):
    data.append((str(resources/filename), 'resources'))
a = Analysis([str(root/'src/main.py')], pathex=[str(root/'src'), str(master/'core/transcriber'), str(master/'core/instagram-scraper')], binaries=[], datas=data,
             hiddenimports=['pystray._win32', 'PIL._tkinter_finder', 'playwright.sync_api'],
             hookspath=[], runtime_hooks=[], excludes=[], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz,a.scripts,[],exclude_binaries=True,name='OutreachMachine',debug=False,
          bootloader_ignore_signals=False,strip=False,upx=False,console=False,
          icon=str(resources/'OutreachMachine.ico'))
coll = COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='OutreachMachine')
