# Outreach Machine — start here

This is the master project for your existing website and Windows app. Make future changes here, rather than in the old scattered copies.

**Website:** https://outreach-tools-blue.vercel.app

**Windows installer:** `releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe`. Double-click it to install. Copy your laptop code from the app into the website. Closing the app window keeps it running in the tray; choose Quit in the tray to stop it.

## Where things are

| Folder | What it contains |
|---|---|
| `apps/website` | The current website: transcription, scraper and Outreach pages, plus their APIs |
| `apps/windows` | Windows window/tray, device/code handling, resources and packaging |
| `core/transcriber` | Existing local transcription pipeline |
| `core/instagram-scraper` | Existing Instagram scanner and website bridge |
| `core/shared` | Reserved for genuinely shared adapters; no new framework |
| `infrastructure` | Database and hosting instructions |
| `releases/windows/0.1.0-rc1` | Current installer, version and checksums |
| `apps/macos`, `releases/macos` | Documentation only; Mac has not been built |
| `docs` | Audit, tests, cleanup and maintenance guides |
| `archive` | Inactive historical sources, private review items and held cleanup candidates; excluded from Git |
| `tools` | Build, audit and isolation-test helpers |

## Change the website

Edit `apps/website`. Test there with Node 22:

```powershell
npm.cmd ci
npm.cmd run build
npm.cmd run lint
npm.cmd run typecheck
npm.cmd test
```

Then, from the master folder, review your changes, commit and push:

```powershell
git status
git add apps/website
git commit -m "Describe the website change"
git push origin main
```

Vercel builds from `apps/website`. Check its dashboard for Ready before assuming an update is live. See `CURRENT STATUS.md` for the latest migration/test status.

## Change the Windows app

Edit `apps/windows/src`, or the relevant module under `core`. Rebuild the installer from the master folder:

```powershell
& '.\tools\build-windows.ps1'
```

The current build uses your existing `.buildenv` and Inno Setup compiler. The output goes to the versioned Windows release folder. Install/test a new release before distributing it. Shared-core changes also require rebuilding Windows.

Website layout changes normally need only a website deployment. Local processing or tray changes need an app rebuild. API/worker protocol changes may need both; keep their request/response formats compatible.

## Never delete these without a replacement

- Source, `.git`, package locks, packaging scripts and useful tests.
- `apps/windows/resources`: the model, browser, FFmpeg, Whisper, icon and licenses.
- The final installer, version and checksums.
- Your ignored local environment file or existing Vercel/Turso settings.
- `%LOCALAPPDATA%\OutreachMachine` if you want to preserve your laptop identity/code and model cache.

`build`, `dist`, `.next` and `node_modules` are generated or installed dependencies. They can be recreated with the documented tools; runtime resources must be retained. Private files and heavy runtime resources are local and ignored by Git, so a Git clone alone does not contain the entire Windows build kit.

Original folders outside this master are preserved. Consult `docs/CLEANUP-REPORT.md` before removing them; legacy desktop/login shortcuts may still launch the standalone helper there.
