> Workspace cleanup update: only the installer is retained. The user removed the portable ZIP. Original sizes/results below are the historical packaging report. Current cleanup validation is in ../audit/CLEANUP-RESULT.md.

# Outreach Machine Windows application

**Release candidate 0.1.0-rc1. Not approved for distribution yet.**

The required clean Windows test has not been performed: this computer is the
development PC, and no usable Windows VM or second PC was available in this
session. Also complete the exact third-party corresponding-source materials
listed in the included notices before public redistribution.

## File to send after final validation

`OutreachMachine-Setup.exe` is the preferred single installer file.
Everything below is in this report's `release` folder.

| Question | Result |
|---|---|
| Installer size | **820,960,889 bytes** (820.96 MB; 782.93 MiB) |
| Portable zip size | **891,583,134 bytes** (891.58 MB; 850.28 MiB) |
| Tested installed files plus model | **1,478,119,268 bytes** (1.48 GB) |
| Model | Included; **487,614,201 bytes** (465.03 MiB) |
| Install Python separately? | No |
| Install FFmpeg separately? | No |
| Use a terminal? | No |
| Unique laptop identity and access code? | Yes; randomly created and saved per Windows user |
| Generate a replacement code? | Yes |
| Does the previous code stop working? | Yes; verified locally and on the live website |
| Multiple laptops on the same website? | Implemented; two identities tested, no job crossover |
| Does closing the window keep the service running? | Yes; hide/reopen tested; real jobs ran in background |
| Can the user fully quit? | Yes; packaged process exit and uninstall tested |
| Optional Windows startup? | Provided; initially disabled; actual Windows-login test pending |
| Clean Windows environment tested? | **No — mandatory release gate still open** |
| Two device identities tested? | **Yes**, including two packaged instances on this PC |
| Second physical computer tested? | No second computer available |
| Personal laptop paths or tokens shipped? | Audit found zero known personal secrets or personal paths |

The portable zip contains the full application folder. Its first setup also
copies the 487,614,201-byte model to the user's app-data folder, so that option
uses additional disk space. The installer puts the model directly in app data.

## Real tests on the development PC

| Test | Observed result |
|---|---|
| Packaged device A: perfectmediax | 9 items; 10.07 seconds |
| Packaged device B: peakpotentialwithmrm | 12 items; 16.79 seconds |
| Packaged standalone local transcription | 438 transcript characters; 15.96 seconds |
| Packaged combined Outreach | Success; 16.59 seconds; transcript and scan errors both null |
| Existing original laptop code and scan worker | Success; 9 items |
| Existing Apify transcription | Success; 434 transcript characters |
| Existing three website pages | All returned successfully; page source was unchanged |
| Device isolation | Other device cannot claim or complete a job |
| Code rotation | Old code rejected; new code resolves to its own laptop |
| Offline laptop | Explicit offline response |
| Invalid worker token / unsupported action | Rejected |
| Window/tray | Close hides; Open restores; code rotation persists |
| Final packaged restart/Quit | Passed; same identity after restart |
| Installer/uninstall | Passed without admin; active app stopped; runtime files removed |
| Cache behavior | Model and identity intentionally preserved after uninstall |

These are measured test runs, not a promise of the same timing on other laptops.
Transcription quality/model and the existing scraper collectors were retained.
The existing website orchestration still runs transcription and scraping in
parallel. New devices use authenticated outbound HTTPS polling; no router or
inbound laptop port is required.

The dependency, file, routing and test records are in `audit` and `tests` in the
portable project. The packaged application audit scanned 1,502 files and the
embedded Python code filenames. Personal codes/tokens, cookies, saved browser
sessions, test identities, and development paths were not shipped.

## Exact paths

Installer: `C:\Users\Bhimanshu\OneDrive\Documents\PORTABLE FILE OUTREACHER\release\OutreachMachine-Setup.exe`

Portable: `C:\Users\Bhimanshu\OneDrive\Documents\PORTABLE FILE OUTREACHER\release\OutreachMachine-Portable.zip`

README: `C:\Users\Bhimanshu\OneDrive\Documents\PORTABLE FILE OUTREACHER\release\README.txt`

Checklist: `C:\Users\Bhimanshu\OneDrive\Documents\PORTABLE FILE OUTREACHER\release\CLEAN-MACHINE-TEST.txt`

## SHA-256

Installer:
`ca05cc64834a739ae8c3013ad08c9412d883861c2e80adbca619ab8e76d38a06`

Portable:
`f55d3967c29c2f8eb9945d8ee744d3a1f98f73d3f7af8509b8b238009d47017f`

## Remaining limitations

- Clean Windows installation and all checklist checks remain mandatory.
- Second-PC testing requires another computer; same-PC identities passed.
- Only Windows 11 x64 Intel/AMD, 8 GB RAM or more is the supported candidate target.
- English CPU transcription retains the existing model; no new GPU implementation.
- Instagram's public availability and rate limits can still affect scans.
- The installer is unsigned; Windows may show its normal reputation prompt.
- Complete the third-party source-distribution record before public redistribution.
- Existing original transcriber/scanner development folders were preserved.
