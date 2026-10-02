# Your 20 questions, answered

All paths below are inside `C:\Users\Bhimanshu\OneDrive\Documents\OUTREACH MACHINE MAIN` unless stated otherwise.

1. **Where do I change the website?** `apps/website`.
2. **Where do I change the Windows app?** `apps/windows/src`; packaging is beside it in `apps/windows/packaging`.
3. **Where is the transcriber?** `core/transcriber/local_services.py`.
4. **Where is the scraper?** `core/instagram-scraper`.
5. **Where will the Mac app go?** `apps/macos`; documentation only for now.
6. **Where is the installer?** `releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe`, 820,960,376 bytes.
7. **Which website source is live?** `apps/website`, deployed from GitHub main; Vercel source commit 6d3c5a1 contains its byte-identical existing UI/API.
8. **Does GitHub push work?** Yes. Normal push preserved the existing main history; safety tag also pushed.
9. **Does Vercel auto-deploy work?** Yes. GitHub-triggered deployment reached Ready with Root Directory apps/website.
10. **Does Turso work?** Yes. Real production jobs succeeded, and every pre-existing identity/code fingerprint stayed unchanged.
11. **Does the Windows app connect to Vercel?** Yes. Tested from a separate temporary installation.
12. **Does transcription work?** Yes. Latest production test returned 438 characters in 22.56 seconds.
13. **Does scraping work?** Yes. Latest production scan found all 9 posts available on perfectmediax in 16.51 seconds.
14. **Does Outreach work?** Yes. Latest production combined result completed in 23.59 seconds.
15. **Can I delete all the scattered original folders?** Not yet. They are preserved, and two legacy Windows startup shortcuts still use originals.
16. **Which originals still have external references?** LOCAL REEL TRANSCRIBER is used by Reel Transcriber.lnk at Windows login; REEL SCRAPER TOOL/dist/Instagram Scanner Tray.exe is used by Instagram Scanner.lnk. These legacy helpers are separate from the self-contained current product. PORTABLE FILE OUTREACHER and ChatGPT/testing are no longer required by the consolidated build/product; keep them temporarily as recovery copies while reviewing the migration.
17. **How do I update the website?** Edit apps/website; run npm ci/build/lint/typecheck/test with Node 22; from master run git add apps/website, git commit and git push origin main. Check Vercel Ready. See README - START HERE.md for exact commands.
18. **How do I build Windows?** From master run `& '.\tools\build-windows.ps1'`. Retained build tools/resources are required. Install/test the resulting versioned installer before sharing it.
19. **Is this ready as a Mac reference?** Yes. Verified Windows logic/source is organized and documented. Mac-specific runtime, tray, credentials and packaging adapters still need work; none were implemented now.
20. **What must I never delete?** Source, .git, packaging/locks/tests, canonical Windows resources, final release/checksums, private local environment/settings, Turso/Vercel credentials, and your Windows OutreachMachine user-data folder if you want your identity/code/model preserved.

## Actual master tree

```text
OUTREACH MACHINE MAIN/
  README - START HERE.md
  CURRENT STATUS.md
  CHANGELOG.md
  apps/website/
  apps/windows/     (src, packaging, .buildenv, resources, tests, tools)
  apps/macos/       (README only)
  core/transcriber/
  core/instagram-scraper/
  core/shared/      (README only)
  infrastructure/database/ and deployment/
  releases/windows/0.1.0-rc1/
  releases/macos/   (README only)
  docs/
  archive/legacy/, _review/, _to-delete/
  tools/
  .git/
```

`build`/`dist` were verified reproducible and removed. Their next rebuild recreates them. `archive/_to-delete` is empty; uncertain legacy material is retained. See CLEANUP-REPORT.md for exact measurements and removal reasons, and FINAL-TEST-REPORT.md for every test.
