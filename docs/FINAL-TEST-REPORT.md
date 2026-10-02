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

Production/GitHub/Vercel post-migration results will be appended after the authorized normal push and deployment complete. Original folders are retained. No Mac development was performed.
