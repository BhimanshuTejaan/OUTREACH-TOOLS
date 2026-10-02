# Temporary installer test directories

The master workspace cleanup completed. Automatic approval review rejected removal of these separately generated test directories with only "blocked by policy" as its reason:

| Temporary path | Bytes |
|---|---:|
| C:\TEMP\OutreachMachine-Consolidation-a69c1f3f | 2,299,637,641 |
| C:\TEMP\OutreachMachine-Consolidation-c6a5fa88 | 1,309,421,319 |

They contain copies of installers, disposable encrypted test identities/model caches and the failed first test installation. Successful test results/evidence are saved in master docs. No process was running from either directory when removal was attempted. They are not required by the product or rebuild.

The user explicitly authorized deletion of both exact directories. A fresh removal attempt after that authorization was still rejected by automatic approval review with only "blocked by policy". Neither directory was deleted. They can be deleted manually in File Explorer; their 3,609,058,960 bytes are outside the master size figures. No alternative deletion method was used to bypass the rejection.
