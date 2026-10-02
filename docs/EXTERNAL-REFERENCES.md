# Old external references

The consolidated website, Windows build, installer and installed processing have no observed dependency on the old source folders. Resources/imports are within the master or installed package; ordinary Windows user data and installed build SDKs are intentional.

Two legacy login startup shortcuts still point to originals:

- `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Reel Transcriber.lnk` launches wscript with arguments referencing `Documents\LOCAL REEL TRANSCRIBER`.
- `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Instagram Scanner.lnk` targets `Documents\REEL SCRAPER TOOL\dist\Instagram Scanner Tray.exe`.

These shortcuts are separate from the current Outreach Machine's own tray app/startup setting. They were not silently changed. Keep those two original folders until the legacy shortcuts are retired or intentionally replaced. Their removal is not needed for using/building the master project.

`Documents\PORTABLE FILE OUTREACHER` and `Documents\ChatGPT\testing` are old source snapshots. No runtime dependency was observed; the current website/GitHub source is in the master. Keep the originals as temporary recovery copies until reviewing this consolidation. Never push the stale old website branch over the new main.

During isolation, LOCAL REEL TRANSCRIBER and PORTABLE FILE OUTREACHER were renamed, both builds succeeded, and originals were restored. REEL SCRAPER TOOL and ChatGPT/testing were locked and could not be renamed. The package/source/path audits still found no references to either in the installed app and children.
