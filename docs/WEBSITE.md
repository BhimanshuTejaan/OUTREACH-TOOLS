# Website maintenance

- Source: `apps/website`.
- Next.js 16.3.4, React 19.2.6, Node 22.x, npm/package-lock.json.
- GitHub: `BhimanshuTejaan/OUTREACH-TOOLS`; production branch `main`.
- Vercel: `zero-velocity-pro/outreach-tools`, Root Directory `apps/website` after migration.
- Production: https://outreach-tools-blue.vercel.app
- Turso/libSQL: `lib/queue-database.ts`; schema `db/setup.sql`.

Pages are `/` (transcription), `/instagram-scraper` and `/outreach-machine`.

Existing APIs remain `/api/transcribe`, `/api/scan`, `/api/outreach`, `/api/devices`, `/api/device-worker`, `/api/local-worker` and `/api/scan-worker`. Same response formats and parallel Outreach orchestration are preserved. Frontend requests remain relative; the production laptop endpoint is external configuration in the Windows app.

## Environment variable names only

Required: `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`. Both were confirmed in Vercel for Production and Preview. Their existing values were not changed.

Optional retained legacy/provider support: `LOCAL_PAIR_CODE`, `LOCAL_WORKER_TOKEN`, `APIFY_API_TOKEN`. Those were not present in the inspected Vercel variable list; no values were added. Apify remains hidden. Existing provider code and legacy routes remain intact.

Store local settings only in ignored `.env.local`; `.env.example` is a blank template. No frontend/public token variables.

## Commands from apps/website

`npm.cmd ci`, `npm.cmd run dev`, `npm.cmd run build`, `npm.cmd run start`, `npm.cmd run lint`, `npm.cmd run typecheck`, `npm.cmd test`.

Compatibility tests create disposable local databases and credentials. They do not reset Turso. Do not run database-import/reset commands during routine updates.

GitHub pushes trigger Vercel. Use the existing project/domain; no new hosting project is needed. See GIT-MIGRATION.md for the safety point and rollback.
