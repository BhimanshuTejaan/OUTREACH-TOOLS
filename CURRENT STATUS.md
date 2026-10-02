# Current status

PRODUCT: Outreach Machine

WEBSITE: Existing production website preserved. Source moved to `apps/website`; Next.js/Vercel, GitHub `BhimanshuTejaan/OUTREACH-TOOLS`, branch main. Local install/build/lint/typecheck and 10 compatibility tests PASS. Production root migration/deployment verification is being finalized; consult docs/FINAL-TEST-REPORT.md for the completed result.

DATABASE: Existing Turso database retained. Read-only check PASS; all pre-existing device identity/access-code fingerprints unchanged. No reset/recreation.

WINDOWS: Version `0.1.0-rc1`. Source `apps/windows`; build `& '.\tools\build-windows.ps1'`; installer `releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe`. Rebuild, package audit and separate-folder installer processing/restart/uninstall checks PASS.

TRANSCRIBER: Working; canonical existing implementation `core/transcriber/local_services.py`.

INSTAGRAM: Working; canonical existing scanner `core/instagram-scraper`. Light remains frozen.

MAC: Not built; docs/placeholders only.

KNOWN VALIDATION LIMITS: Tested on this computer, not a clean VM or second computer. Old LOCAL REEL TRANSCRIBER and PORTABLE FILE OUTREACHER folders were successfully hidden during both rebuilds and restored. REEL SCRAPER TOOL and ChatGPT/testing were locked; static source/package audit and installed runtime-path monitoring found no references to them. Original folders remain untouched after restoration. Old legacy shortcuts/login startup can still refer to originals and need review before those originals are deleted.
