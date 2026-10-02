# Cleanup report

Measured logical bytes on 2026-10-02. The original four copied projects totalled **6,115,735,900 bytes**. Audit-inventory includes the initial 4,519-byte audit helper in addition to those four projects.

## What made the copied project large

The current Windows source resources, its unpacked dist resource copies, compressed installer, two website dependency trees, standalone scanner builds/executables and duplicate standalone model made up most of the 6.12 GB. No folder was deleted solely because of its name.

## Verified removal manifest

| Path | Bytes removed | Reason |
|---|---:|---|
| `archive/_to-delete/old-sites-node_modules` | 811,951,302 | Inactive reproducible Sites dependencies; source/lock/history kept |
| `archive/_to-delete/standalone-scanner-build` | 204,105,247 | Superseded generated scanner intermediate; source/spec/tests kept |
| `archive/_to-delete/standalone-scanner-dist` | 185,991,390 | Superseded standalone executables; integrated installer tested |
| `archive/_to-delete/duplicate-standalone-model.bin` | 487,614,201 | Exact SHA256 match to canonical model; tests passed |
| `archive/_to-delete/old-windows-build` | 22,561,768 | Old generated intermediate; new installer rebuilt twice |
| `archive/_to-delete/old-windows-dist` | 1,470,804,344 | Old packaged duplicate resources; rebuilt installer tested externally |
| `apps/windows/build` | 22,612,230 | New reproducible intermediate; build/test evidence retained |
| `apps/windows/dist` | 1,473,263,943 | New reproducible unpacked app; matching final installer tested externally |
| `archive/_review/pre-consolidation/OutreachMachine-Setup.exe` | 820,214,150 | Exact installer copy still preserved in original folder; new installer tested |

These removal bytes include temporary builds created during consolidation; net before/after savings are measured separately below.

## Duplicate details

- Model SHA256 c6138d6d58ecc8322097e0f987c32f1be8bb0a18532a3f88f734d1bbf9c41e5d: standalone source duplicate and old dist duplicate removed; new verification dist also removed after installer validation. One canonical source model remains; compressed installer model is required.
- Chromium: old and verification dist browser trees removed; large-file hashes match canonical resources. Canonical Chromium is retained.
- FFmpeg/runtime: old and verification dist copies removed; matching DLL hashes are in AUDIT-INVENTORY.md. Canonical source resources and required .buildenv Playwright/Python build dependencies remain.
- Old Sites node_modules and standalone scanner build/dist removed; source, lockfiles, spec, history and useful tests retained.
- Old installer duplicate removed from review only after matching it to the untouched original installer; the new final installer remains.

## Keep during development

- apps/website/node_modules and .next: a single current dependency/build set, convenient for local work; ignored/reproducible.
- apps/windows/.buildenv and tools/InnoSetup: build tools, retained; not installed runtime.
- apps/windows/resources: canonical model/browser/media/Whisper/icon/licenses, retained intact.
- Source, packaging, tests, history, installer, docs and private environment/data, retained.

## Legacy/review

Old Sites Git history/source, standalone tool source and uncertain old scan/debug/private data remain in ignored archive/legacy. No uncertain material was erased. Holding area archive/_to-delete is now empty. Old original folders outside master remain preserved. See EXTERNAL-REFERENCES.md for two legacy startup links that still need review.

## Release

Only installer, no portable ZIP. File: `releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe`. Size: 820,960,376 bytes. Exact checksum is in the versioned checksums.txt.

## After cleanup size snapshot

| Top-level | Bytes |
|---|---:|
| `apps` | 2,040,377,011 |
| `releases` | 820,970,572 |
| `archive` | 77,672,455 |
| `docs` | 17,003,812 |
| `.git` | 380,711 |
| `core` | 291,029 |
| `tools` | 29,222 |
| `(root files)` | 6,454 |
| `infrastructure` | 1,420 |

BEFORE: 6,115,735,900 bytes

AFTER: 2,956,732,686 bytes

NET SPACE SAVED: 3,159,003,214 bytes

The .git/docs totals can increase slightly with final report commits. Generated build/dist can be recreated with tools/build-windows.ps1. macOS was not started.
