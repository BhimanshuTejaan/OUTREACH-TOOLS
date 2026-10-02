# How the existing system works

The browser talks to the Next.js website on Vercel. Its API uses Turso/libSQL for devices, access-code hashes and queued work. The Windows tray app registers its own identity, sends heartbeats and claims work belonging to that device. Two worker threads run transcription and Instagram scanning independently. The website joins both results into the existing Outreach Context.

## Canonical versions identified before moving

- Website: `testing/reel-transcriber-vercel`, Next.js 16.3.4, React 19.2.6, Node 22; GitHub `BhimanshuTejaan/OUTREACH-TOOLS`, branch `main`, commit `fc1c1656091abf52e7479f013024a948c0f5cc1f`. Vercel dashboard confirmed this exact production commit and Ready status.
- Production: https://outreach-tools-blue.vercel.app, Vercel project `zero-velocity-pro/outreach-tools`.
- Database adapter: website `lib/queue-database.ts`, using @libsql/client 0.18.0. Schema: `db/setup.sql`. No production database reset or access-code rotation is part of consolidation.
- Windows: `PORTABLE FILE OUTREACHER/src`, version `0.1.0-rc1`. `app_paths.py` already points to the Vercel production URL.
- Transcriber actually used by Windows: `src/local_services.py`: yt-dlp → FFmpeg → whisper-cli, small.en model, existing CPU/thread settings. No processing algorithm changes planned.
- Scraper actually used by Windows: `src/instagram_scraper` plus `src/website_bridge.py`; existing Light scanner, owner resolution and report output retained.
- Build: `packaging/build.ps1`, PyInstaller `OutreachMachine.spec`, Inno Setup `installer.iss`, `package_release.py`. Canonical resources are the Windows project's `resources`; `.buildenv` and `tools/InnoSetup` are needed for building.
- Installer before consolidation: `release/OutreachMachine-Setup.exe`, 820,214,150 bytes, SHA256 `2337ec065c5d23c618f0daa19a089b27f533ced55b8edb124ec308ab61cace80`.

## Dependency trace and safe structure

Website stays self-contained in `apps/website`; its UI, API code, schema and dependency lock are moved intact. Vercel must use that directory after the Git root migration.

Windows remains in `apps/windows` with its build environment, resource directory, Inno Setup tool and packaging source. In development `app_paths.py` adds the two shared Python core directories. PyInstaller includes those directories in its module search path; frozen modules continue importing the same names. Runtime resource lookup still uses PyInstaller's `_MEIPASS` and the user's Local AppData for identities/model cache/logs.

`core/transcriber/local_services.py` is the existing local service implementation, not a new model or transcriber. `core/instagram-scraper` holds the unchanged scanner package and website bridge. Windows-specific resource/data adapters remain in Windows source. No artificial shared framework is introduced.

Windows outputs go to `releases/windows/0.1.0-rc1`. Installer model placement and installed directory stay the same. Rebuilds create disposable `apps/windows/build` and `apps/windows/dist`.

Legacy sources and their Git history stay in ignored `archive/legacy`. Private identities/settings and uncertain snapshots remain ignored in their existing local folders or `archive/_review`. Generated/duplicate candidates are held in `archive/_to-delete` until testing proves the canonical source and rebuilt installer work.

No original folder outside the master is deleted. Temporarily hiding those folders is only an isolation check and must be reversed afterwards.
