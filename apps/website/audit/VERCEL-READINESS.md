# Vercel readiness audit — October 2, 2026

## Result

YES: source is prepared and locally tested for Vercel's Next.js deployment environment.

NOT YET: no Vercel deployment or hosted Turso database was created or tested. The database must be provisioned/imported and the laptop app must target the new production URL before a complete production cutover works.

## Original inspected project

- Actual original source: `C:\Users\Bhimanshu\OneDrive\Documents\ChatGPT\testing\reel-transcriber`
- User-supplied `ChatGPT\testing-` path: not present.
- Baseline commit: `c8b9389286c714ada5b1cfa7accb37c9d20524c4`.
- Original framework: Next.js App Router-shaped React project, executed with Vinext 1.0.0-beta.5/Vite 8 and Cloudflare Workers, D1 SQLite queues.
- Original source Git status remained clean; no live deployment or access-setting changes were made.
- Vercel copy: sibling `reel-transcriber-vercel`, standard Next.js 16.3.4 / React 19.2.6, Node 22.x.

## Changes limited to deployment compatibility

1. Replaced package build/dev/start scripts with native Next.js commands; generated a separate package lock. Removed Cloudflare/Vinext build dependencies from this copy.
2. Added `lib/queue-database.ts`, a libSQL transport retaining the methods actually used by the D1 routes: prepare, bind, first, all, run and change counts. Atomic SQLite UPDATE ... RETURNING claims are preserved.
3. Added server-only `lib/runtime-env.ts`; redirected environment imports and changed D1 type annotations to the adapter type in API/helpers. `db/index.ts` now uses the libSQL Drizzle driver.
4. Explicit Node runtime, force-dynamic handling and 60-second route request budget. No polling interval or job orchestration changes.
5. Changed only the device-registration IP lookup for Vercel's trusted platform header.
6. Added full database setup SQL, a local access-state import script, blank environment example, upload exclusions and this guide.

No `vercel.json` is needed. Native Next.js output and package scripts are automatically detected.

## Preserved surfaces

Pages: `/`, `/instagram-scraper`, `/outreach-machine`.

API routes: `/api/transcribe`, `/api/scan`, `/api/outreach`, `/api/local-worker`, `/api/scan-worker`, `/api/devices`, `/api/device-worker`.

All 75 UI/source asset files compared byte-for-byte equal. Four additional logic files also compared equal: browser polling, context builder, structured result assembly, provider configuration. Total preserved manifest: 79 files, zero mismatches. The private development manifest is in `.test-runtime/preservation-manifest.json`.

No old `chatgpt.site` domain, `cloudflare:workers` import, `NEXT_PUBLIC` credential or recognizable literal secret was found in the Vercel app/components/lib/db runtime source. Frontend API fetches already use relative paths; Instagram and Apify external service URLs were retained.

Unused starter ChatGPT sign-in helper code was retained, but no current page or route calls it. The working website is anonymous-compatible and relies on its existing laptop access-code/device checks.

## Storage/process audit

- D1 currently holds devices, registration limits, legacy code hash, transcript jobs, scan jobs and Outreach jobs.
- Read-only export saved five device identities and one legacy code-hash record. No secret values or hashes were printed. Import regression verified every exported identity/hash and refusal to overwrite existing records.
- Production replacement is a durable remote Turso/libSQL database. Local SQLite used only for tests; Vercel file URLs are rejected.
- No application endpoint requires persistent local disk, FFmpeg, Whisper, Chromium or an always-running hosted process. Those services stay on the laptop.
- No WebSockets or SSE are used. Browser and laptop polling are retained. Browser scan/Outreach branches poll each second; standalone transcription page retains its three-second polling; Outreach synchronous route retains its 2.5-second checks and 25-second wait/fallback.
- Browser remembers an opted-in access code in localStorage. A new domain starts with separate browser storage, so users paste their same code once again.

## Local tests

- Production builds passed on Node 24.18.0 and on the target Node 22.23.3.
- ESLint and TypeScript passed.
- Final Node 22 run: 10 compatibility tests passed, 0 failed, approximately 6.8 seconds.
- Coverage: three pages/favicon; invalid input/origin/access code; worker authentication; hidden Apify POST protection; standalone queues; complete Outreach structure/cached result; partial branch failure; default wait response; per-device registration/heartbeat/isolation; four concurrent claims returning only one job; code rotation; server restart with persistent queues/results; existing signed Apify GET with fixture; access-state import/refusal to overwrite.
- Automated provider tests use fixtures and do not call a paid Actor. A new paid Apify run was not performed because the current public provider is intentionally disabled.

## Real processing test — existing laptop code

Input: `https://www.instagram.com/reel/DdtsD7JKvlK/`.

Ran the packaged app's existing DeviceClient, LocalServices, downloader, FFmpeg, Whisper binary/model and scanner code against the local production Next.js build. The test used a disposable device identity and temporary URL override; it did not change the installed app or processing source.

| Measurement | Result |
| --- | --- |
| Final Outreach status | success |
| Owner | perfectmediax |
| Transcript characters | 438 |
| Recent posts returned | 9 (all available for this account) |
| Pinned / highlight items returned | 0 / 0 for this account |
| Scan branch started | 0.644 s |
| Transcription branch started | 0.657 s |
| Scan branch finished | 14.159 s |
| Transcription branch finished | 18.564 s |
| Final response received | 19.47 s |
| Additional standalone real profile scan | complete, 9 posts |

Branches overlapped; start difference was approximately 0.013 seconds. This is a compatibility test, not a before/after speed claim. Account-specific fields unavailable upstream remain unavailable; fixture tests separately verified preservation of 22 Highlights, metrics, pinned data and full captions.

Full real structured result and timing are retained locally in `.test-runtime/real-result.json` and `real-summary.json` and excluded from upload.

## Browser verification

At 375×812, all three pages had no horizontal overflow, retained both Paste controls, and did not expose Apify. At 1440×1000, Outreach retained its 400px/744px two-column layout without overflow. Paste and Clear worked. The local desktop screenshot is `.test-runtime/vercel-desktop.png`. No visual redesign or CSS change was made.

## Required before production cutover

1. Create remote database; run local `db:import-access` against it; add required variables in Vercel.
2. Deploy the source when the user authorizes/does it; test public production access and runtime logs.
3. Point the Windows app at that stable production URL. Current packaged `app_paths.py` SITE and legacy helper SITE_API/SCAN_API constants still target ChatGPT Sites. Existing installer needs an address-only rebuild/update; no laptop files were modified here.
4. Recheck real flows using Vercel and remote Turso, because the local tests used local SQLite rather than a provisioned remote database. Vercel's Linux runtime has not been exercised remotely without deployment permission.
5. Finish outstanding jobs on the old website; refresh access export if codes changed; keep the old Site until the new production end-to-end run passes.

The source is ready to deploy; infrastructure setup and the laptop URL change are necessary. Deploying the website alone will not make the existing installed app talk to a different host.
