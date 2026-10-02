# Consolidation validation

## Completed before GitHub/Vercel migration

| Check | Result | Evidence |
|---|---|---|
| Website install and Node 22 production build | PASS | website-install.log, website-build.log |
| Website lint/typecheck | PASS | website-lint.log, website-typecheck.log |
| Website APIs/device routing/parallel output | PASS | 10 compatibility tests, website-tests.log; isolated SQLite only |
| Scraper existing behavior | PASS | 16 retained tests, scraper-tests.log |
| Source preservation | PASS | 109/110 audited source files byte-identical; only Windows development search-path adapter changed |
| Windows installer rebuild | PASS | windows-build.log and windows-isolated-build.log |
| Package credential/path audit | PASS | 1,502 files; no known private secrets/personal paths/configuration bundled |
| External installer + Vercel connection | PASS | installer-isolation-results.json |
| Local transcription | PASS | Real Instagram Reel, 438 transcript characters; 23.50 seconds in complete passing test |
| Instagram scan | PASS | perfectmediax, all 9 available items; 18.09 seconds |
| Combined Outreach | PASS | Full combined result, 27.57 seconds during concurrent build activity; no speed optimization claimed |
| Access code/device persistence | PASS | Isolated code rotated, old code rejected, restart preserved identity/new code |
| Tray/background and explicit Quit | PASS | processing while hidden; source close/open/quit handlers, window-test-results.json |
| Uninstall | PASS | Stops disposable instance, removes runtime; existing installed registration/startup restored |
| Existing Turso/device codes | PASS | Read-only SQL and baseline fingerprints unchanged; no production reset |
| Old-folder dependency check | PASS with stated limit | Two old folders hidden during both rebuilds; two locked. Installed app/children runtime monitoring found zero development-folder references; code imports/resources audited |

## Limitations

The separate-folder test is on the same machine/account. No clean Windows VM or different computer was available. The installed app uses ordinary Windows user data by design; that is not a development-folder dependency.

## Completed after production migration

| Check | Result | Evidence |
|---|---|---|
| Canonical root Git/history | PASS | Master .git; safety tag pushed; existing main history retained |
| Normal GitHub push | PASS | fc1c165 → 6d3c5a1, no force push |
| Vercel automatic production deployment | PASS | Deployment DxitGbh4EPMRGHU6V38KDmZnfu2d, Ready, commit 6d3c5a1 |
| Vercel Root Directory | PASS | apps/website saved and verified after reload |
| Turso/existing device and code state | PASS | Read-only baseline fingerprints unchanged; no credentials/database settings changed |
| Latest installer on production | PASS | Installer SHA256 matched the separately installed test copy before cleanup |
| Production access-code/device connection | PASS | Disposable test identity; existing user identities untouched |
| Production local transcription | PASS | 438 characters, 22.56 seconds |
| Production Instagram scraper | PASS | perfectmediax, 9 available posts, 16.51 seconds |
| Production Outreach | PASS | Full transcript and combined context, 23.59 seconds, while tray/background worker active |
| Code generation/restart/uninstall | PASS | Disposable code only; restart persists; existing uninstall/startup settings restored |
| Mobile and desktop website | PASS | All three pages at 375×812 and 1440×900; no overflow; 2 Paste buttons each; Apify hidden |
| Working APIs and output format retained | PASS | Website UI/API files moved byte-identically; existing compatibility and real production tests |

The real production test returned JSON through the same website APIs. The responsive browser check verified pages/layout/controls; it did not submit another redundant processing job. No speed improvement is claimed in this consolidation task.

Original folders are retained. Legacy startup shortcuts still reference the standalone transcriber/scanner originals; see EXTERNAL-REFERENCES.md before deleting those. No Mac development was performed.

## After verified cleanup

The 10 website compatibility tests and 16 scraper tests were rerun and all passed. All 363 canonical runtime resource files were hashed; large canonical resource hashes match the pre-consolidation inventory. The latest installer matched the externally tested installer before unpacked build/dist were removed. No source, canonical runtime resource, environment or user identity was removed.

The subsequent validation-document commit `7df9f17` also reached Vercel Ready. Two external temporary installer-test directories remain: automatic approval review rejected their removal even after explicit user authorization. See TEMP-TEST-CLEANUP.md; their size is excluded from the master workspace totals.
