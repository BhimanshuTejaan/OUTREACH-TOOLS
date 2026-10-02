# Turso database

The canonical schema remains `apps/website/db/setup.sql`; the adapter is `apps/website/lib/queue-database.ts`. Keeping the schema beside its existing scripts avoids introducing a duplicate.

Production stores devices, access-code hashes, registration limits and transcription/scan/outreach queues. The Windows app stores its own identity encrypted in Windows user data. Never reset or recreate the production database during a website/app update.

Environment names: `TURSO_DATABASE_URL`, `TURSO_AUTH_TOKEN`. Values stay in Vercel settings and the ignored local `apps/website/.env.local`. Never put values in docs, Git or browser code.

Compatibility tests use disposable local SQLite databases, not production. `db:import-access` is a one-time migration tool that refuses to overwrite access records; do not run it on the current production database.
