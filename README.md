# Outreach Machine — Vercel version

Deployment preparation only. Nothing has been published to Vercel.

## Use this folder

`C:\Users\Bhimanshu\OneDrive\Documents\ChatGPT\testing\reel-transcriber-vercel`

The requested `ChatGPT\testing-` path does not exist. The working source was found in `ChatGPT\testing\reel-transcriber`. That source and its live ChatGPT Site were left unchanged. This separate copy preserves all three pages and all seven API routes.

## What changed

- Standard Next.js 16.3.4 replaces the Vinext/Cloudflare build wrapper.
- `npm run build` produces a normal Next.js deployment. Vercel auto-detects it; no `vercel.json` or custom output directory is needed.
- Cloudflare D1 bindings are replaced by a small Turso/libSQL database adapter. Existing SQL, job formats, atomic claims, access checks and responses are retained.
- Server credentials come from environment variables. The registration rate limit reads Vercel's platform IP header.
- Routes explicitly use Node.js, uncached responses and a 60-second maximum request duration.
- UI files, processing logic, provider visibility and context formatting are unchanged.

## Environment variables

| Name | Required? | Purpose |
| --- | --- | --- |
| TURSO_DATABASE_URL | Yes | Remote Turso/libSQL database URL |
| TURSO_AUTH_TOKEN | Yes | Database authentication token |
| LOCAL_PAIR_CODE | Legacy laptop helper only | Existing legacy pairing fallback |
| LOCAL_WORKER_TOKEN | Legacy laptop helper only | Existing legacy worker authentication |
| APIFY_API_TOKEN | Optional | Retained Apify integration |

The packaged per-device Outreach Machine app uses device identities stored in the database. It does not need a shared laptop token. Preserve the legacy variables if using `LOCAL REEL TRANSCRIBER` instead. Apify remains hidden and new public Apify jobs remain blocked, exactly as on the current website. Existing signed Apify result retrieval is preserved.

Do not prefix these variables with `NEXT_PUBLIC_`. Do not put their values into source code, GitHub or chat messages.

## Database setup — do this before switching users over

The old database is hosted by ChatGPT Sites. Vercel cannot automatically reuse that binding. A separate durable hosted database is required; in-memory storage and Vercel-local SQLite files are not a replacement.

1. Create a remote Turso/libSQL database at [Turso](https://turso.tech/).
2. Obtain its database URL and authentication token.
3. In this local folder, copy `.env.example` to `.env.local`. Set the two database variables there. Add the legacy and Apify variables when applicable, retaining their existing values.
4. Open PowerShell in this folder and run:

```powershell
npm.cmd ci
npm.cmd run db:import-access
```

The import command creates all tables and imports the private snapshot in `migration-private/access-state.json`. The snapshot contains all five existing device identity records and the legacy rotated access-code hash extracted on October 2, 2026. It preserves access-code/token hashes and resets online status until each laptop sends a heartbeat. The command refuses to overwrite existing access records. Use a fresh database for the migration.

Keep the snapshot local: it is excluded from Git and Vercel uploads. If codes change after the snapshot, refresh the export before cutover. Pending jobs should finish on the old website; job history is not imported. The old website and its database are untouched.

For a separate new installation without existing access records, use `npm.cmd run db:setup` instead. The setup command is idempotent. It does not modify any ChatGPT Sites database.

## Exact Vercel steps

1. Publish only this source folder to a private GitHub repository, excluding the private/generated folders below. GitHub Desktop's **Add local repository** can use this folder.
2. In Vercel choose **Add New → Project**, then import that repository.
3. Confirm **Framework Preset: Next.js** and **Node.js: 22.x**.
4. Leave the output directory at Vercel's Next.js default. Build command is `npm run build`; install command is `npm ci`.
5. Add the environment variable names above under the project's Environment Variables. Use the same remote database configured locally. Set Production values; use a separate database for Preview deployments to avoid test jobs entering the production queue.
6. Keep Fluid Compute enabled. Each API route has `maxDuration = 60` and uses the Node.js runtime.
7. Deploy when you decide to. Copy the stable production domain, not a changing generated preview URL.
8. The production domain must be publicly reachable, just like the original website. Vercel's Standard Protection can protect previews while leaving the production domain public. A Vercel login wall on production would prevent the laptop worker connecting; the existing app access-code checks still protect job creation.
9. Update the laptop's website address as described below, restart the laptop app, and verify it connects.
10. Run transcription, profile scan, Outreach Machine, code rotation, and a mobile paste/copy check against the actual production URL before retiring the old website or cancelling hosting it depends on.

## Important: existing Windows app connection

Deploying the website does **not** redirect the already-installed Windows app. The following existing source constants still point to ChatGPT Sites:

- `PORTABLE FILE OUTREACHER\src\app_paths.py`: `SITE`
- `LOCAL REEL TRANSCRIBER\reel_transcriber.py`: `SITE_API` and `SCAN_API`

After Vercel gives you the production URL:

- Packaged app: replace only the `SITE` URL with the new production origin, then rebuild the Windows installer through its existing `packaging\build.ps1` process. Install the update while retaining the existing user data/device identity. Do not reset the access code or reinstall its model unnecessarily.
- Legacy Python helper: update `SITE_API` to the new origin plus `/api/local-worker`, and `SCAN_API` to the new origin plus `/api/scan-worker`; restart the helper. Keep `website_worker.json` credentials unchanged and match the legacy Vercel environment variables.

No installed app, installer, laptop source or laptop credential was changed in this task because the new URL does not exist yet. Updating this connection is a mandatory cutover step; the current installer will otherwise keep talking to the old website. The real local test used the existing device client and processing code with a temporary test-only address override.

## Do not upload

- `node_modules/`, `.next/`, `.vercel/`, `.test-runtime/`, `migration-private/`
- `.env`, `.env.local`, or any other real environment file
- SQLite files, logs, screenshots, private exports and worker credentials
- The original website's `.openai/`, `.wrangler/`, `.sites-runtime/`, `dist/` or its archived TAR files
- Windows installers, FFmpeg, Chromium, Whisper/model files or the Windows packaging workspace

Upload `.env.example` with blank placeholders, `package.json`, `package-lock.json`, the source folders, configuration files, `db/setup.sql`, and the scripts. `.gitignore` and `.vercelignore` already exclude local/private files. Tests are useful in Git but excluded from direct Vercel uploads.

## Local verification

```powershell
npm.cmd run build
npm.cmd run lint
npm.cmd run typecheck
npm.cmd test
```

The test command starts a production server on loopback, exercises real API/SQL queues using disposable local SQLite and generated test credentials, then stops it. Apify is mocked so tests consume no credits. These tests do not modify production data. Local SQLite is allowed for testing only; the runtime rejects local file storage when running on Vercel.

See [VERCEL-READINESS.md](audit/VERCEL-READINESS.md) for measured real-run results and the remaining production checks.

## Hosting limits relevant to this app

- Vercel functions have finite request durations. Our existing Outreach POST waits approximately 25 seconds and falls back to its existing poll URL. The heavy processing continues on the laptop, not inside Vercel.
- Job state must remain in the hosted database so separate serverless invocations can see it. No permanently running website process is required.
- The existing worker uploads are limited to roughly 500–600 KB, below Vercel's 4.5 MB function payload cap.
- Frequent laptop heartbeats and job polling count toward Vercel/database usage. Limits and charges depend on those providers' plans.
- Vercel Hobby is for personal, non-commercial use. Review the appropriate plan if operating this as a business tool.

Sources: [Next.js on Vercel](https://vercel.com/docs/frameworks/full-stack/nextjs), [Turso JavaScript SDK](https://docs.turso.tech/sdk/ts/reference), [Function limits](https://vercel.com/docs/functions/limitations), [Deployment protection](https://vercel.com/docs/deployment-protection), [Hobby plan](https://vercel.com/docs/plans/hobby).
