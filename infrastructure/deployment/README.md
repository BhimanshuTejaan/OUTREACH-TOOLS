# Deployment

GitHub: https://github.com/BhimanshuTejaan/OUTREACH-TOOLS

Vercel project: `zero-velocity-pro/outreach-tools`. Production: https://outreach-tools-blue.vercel.app

After consolidation Vercel Root Directory is `apps/website`, framework Next.js, production branch `main`. Standard npm build and Next.js output detection remain in use; no Docker, new package manager or unnecessary vercel.json.

Follow `docs/GIT-MIGRATION.md` for the tested migration gates and rollback. Git push triggers Vercel; Windows installer rebuilding is separate.
