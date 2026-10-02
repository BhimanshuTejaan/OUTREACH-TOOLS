# Git and production migration plan

## Verified starting point

The canonical website's `main` HEAD and remote `main` are `fc1c1656091abf52e7479f013024a948c0f5cc1f`. Vercel's production dashboard shows that same commit, GitHub repository `BhimanshuTejaan/OUTREACH-TOOLS`, Ready status and production domain `outreach-tools-blue.vercel.app`.

## Sequence

1. Create local tag `pre-consolidation-2026-10-02` at this commit. Capture source hashes and inventory. Retain all old Git histories locally.
2. Move the canonical `.git` to the master root and its working files to `apps/website`. This preserves the existing commit graph. Keep archive/private/runtime/generated output ignored.
3. Move Windows source and shared Python modules with only necessary search/resource/output path adapters. Preserve current version and runtime behavior.
4. Install/build/lint/typecheck/test the website. Rebuild and test the Windows installer and processing from an external test directory before any production update.
5. Once local gates pass, set this existing Vercel project's Root Directory to `apps/website`. Do not alter database credentials or protection settings. This setting applies to the next deployment, not the running one.
6. Commit consolidation, audit the exact staged file list for secrets and large runtime files, and push normally to `origin main`. No force push. If remote has advanced, stop and integrate that change before pushing.
7. Watch GitHub-triggered Vercel deployment until Ready; verify deployed source commit and real production flows. Save evidence in the final test report.

If Vercel settings cannot be accessed, do not push an incompatible repository layout: leave the existing production commit live and document the pending migration. Rollback uses the safety tag and restores Vercel Root Directory to the prior value. Never reset Turso as a rollback step.

The old external checkout remains a historical snapshot after migration; do not push its stale branch over the new main. Work from the master folder.
