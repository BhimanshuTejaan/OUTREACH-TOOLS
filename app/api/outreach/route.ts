import type { QueueDatabase } from "@/lib/queue-database";
import { APIFY_PUBLIC_ENABLED, DEFAULT_TRANSCRIPTION_MODE } from "@/lib/providers";
import { env } from "@/lib/runtime-env";
import { GET as pollScan, POST as startScan } from "@/app/api/scan/route";
import { GET as pollTranscription, POST as startTranscription } from "@/app/api/transcribe/route";
import { laptopTarget } from "@/lib/local-access";
import { validateMediaUrl, type ScanResult } from "@/lib/browser-jobs";
import { ensureOutreachJobsTable } from "@/lib/outreach-jobs";
import { assembleOutreachResult } from "@/lib/outreach-result";

const reply = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
type JobRow = {
  id: string;
  media_url: string;
  transcript_job: string | null;
  scan_job: string | null;
  transcript_error: string | null;
  scan_error: string | null;
  result_json: string | null;
  created_at: number;
};

function database(): QueueDatabase | null {
  return (env as unknown as { DB?: QueueDatabase }).DB || null;
}

async function startExistingRoute(
  handler: (request: Request) => Promise<Response>,
  path: string,
  body: Record<string, unknown>,
  requestUrl: string,
) {
  try {
    const response = await handler(new Request(new URL(path, requestUrl), {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    }));
    const data = await response.json() as { job?: string; error?: string };
    return response.status === 202 && data.job
      ? { job: data.job, error: null }
      : { job: null, error: data.error || "Could not start this job." };
  } catch {
    return { job: null, error: "Could not start this job. Please try again." };
  }
}

async function checkExistingRoute(
  handler: (request: Request) => Promise<Response>,
  path: string,
  job: string | null,
  existingError: string | null,
  requestUrl: string,
) {
  if (!job) return { pending: false, data: null, error: existingError || "This job did not start." };
  try {
    const url = new URL(path, requestUrl);
    url.searchParams.set("job", job);
    const response = await handler(new Request(url));
    const data = await response.json() as Record<string, unknown>;
    if (data.pending) return { pending: true, data: null, error: null };
    if (!response.ok) return { pending: false, data: null, error: String(data.error || "This job failed.") };
    return { pending: false, data, error: null };
  } catch {
    // A temporary check failure should not discard an already running job.
    return { pending: true, data: null, error: null };
  }
}

async function currentResult(db: QueueDatabase, id: string, requestUrl: string): Promise<Response> {
  const row = await db.prepare(
    "SELECT id,media_url,transcript_job,scan_job,transcript_error,scan_error,result_json,created_at FROM outreach_jobs WHERE id=? AND created_at>?"
  ).bind(id, Date.now() - 60 * 60 * 1000).first<JobRow>();
  if (!row) return reply({ error: "This request has expired. Start a new Outreach request." }, 404);
  if (row.result_json) return reply(JSON.parse(row.result_json));

  const [transcription, scanner] = await Promise.all([
    checkExistingRoute(pollTranscription, "/api/transcribe", row.transcript_job, row.transcript_error, requestUrl),
    checkExistingRoute(pollScan, "/api/scan", row.scan_job, row.scan_error, requestUrl),
  ]);
  if (transcription.pending || scanner.pending) {
    return reply({ status: "processing", job: id, poll_url: `/api/outreach?job=${id}` }, 202);
  }
  const transcript = typeof transcription.data?.text === "string" ? transcription.data.text : null;
  const scan = scanner.data?.result && typeof scanner.data.result === "object"
    ? scanner.data.result as ScanResult : null;
  if (!transcript && !scan) {
    return reply({ status: "failed", errors: {
      transcript: transcription.error, scan: scanner.error,
    } }, 502);
  }
  const result = assembleOutreachResult(row.media_url, scan, transcript, {
    transcript: transcription.error || undefined,
    scan: scanner.error || undefined,
  });
  await db.prepare("UPDATE outreach_jobs SET result_json=?,updated_at=? WHERE id=?")
    .bind(JSON.stringify(result), Date.now(), id).run();
  return reply(result);
}

export async function POST(request: Request) {
  if (request.headers.get("origin") && request.headers.get("origin") !== new URL(request.url).origin) {
    return reply({ error: "Request origin not allowed." }, 403);
  }
  const raw = await request.text();
  if (raw.length > 4096) return reply({ error: "The link is too long." }, 400);
  let input: { url?: string; mode?: string; accessCode?: string; wait?: boolean };
  try { input = JSON.parse(raw); } catch { return reply({ error: "Enter a valid Instagram Reel or post URL." }, 400); }
  const mediaUrl = validateMediaUrl(input.url || "");
  if (!mediaUrl) return reply({ error: "Enter a public Instagram Reel or post URL, not a profile URL." }, 400);
  const mode = input.mode || DEFAULT_TRANSCRIPTION_MODE;
  if (mode !== "local" && mode !== "apify") return reply({ error: "Choose Local or Apify transcription." }, 400);
  if (mode === "apify" && !APIFY_PUBLIC_ENABLED) return reply({ error: "Apify is currently unavailable. Use your computer and laptop access code." }, 403);
  const target = await laptopTarget(input.accessCode || "");
  if (!target) {
    return reply({ error: "That laptop access code is incorrect. Copy the code shown in your Reel Transcriber app." }, 403);
  }
  if (!target.online) return reply({ error: "Your computer is offline. Start Outreach Machine on your PC and try again." }, 409);
  const db = database();
  if (!db) return reply({ error: "The website's local queue is not configured yet." }, 503);
  await ensureOutreachJobsTable(db);

  // These call the already working routes. Starting both promises before awaiting
  // lets transcription overlap owner resolution and the profile scan on the laptop.
  const [transcription, scanner] = await Promise.all([
    startExistingRoute(startTranscription, "/api/transcribe", { url: mediaUrl, mode, accessCode: input.accessCode }, request.url),
    startExistingRoute(startScan, "/api/scan", { kind: "outreach", value: mediaUrl, accessCode: input.accessCode }, request.url),
  ]);
  if (!transcription.job && !scanner.job) {
    return reply({ status: "failed", errors: { transcript: transcription.error, scan: scanner.error } }, 502);
  }
  const id = crypto.randomUUID();
  const now = Date.now();
  await db.prepare("DELETE FROM outreach_jobs WHERE created_at<?").bind(now - 60 * 60 * 1000).run();
  await db.prepare(
    "INSERT INTO outreach_jobs (id,media_url,mode,transcript_job,scan_job,transcript_error,scan_error,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)"
  ).bind(id, mediaUrl, mode, transcription.job, scanner.job, transcription.error, scanner.error, now, now).run();
  if (input.wait === false) return reply({ status: "processing", job: id, poll_url: `/api/outreach?job=${id}` }, 202);

  // Most current runs finish within this single request. Longer jobs continue
  // in the existing queues and can be read through GET on the same route.
  const deadline = Date.now() + 25_000;
  while (Date.now() < deadline) {
    const result = await currentResult(db, id, request.url);
    if (result.status !== 202) return result;
    await new Promise(resolve => setTimeout(resolve, 2500));
  }
  return reply({ status: "processing", job: id, poll_url: `/api/outreach?job=${id}` }, 202);
}

export async function GET(request: Request) {
  const id = new URL(request.url).searchParams.get("job") || "";
  if (!/^[0-9a-f-]{36}$/i.test(id)) return reply({ error: "Provide a valid Outreach job ID." }, 400);
  const db = database();
  if (!db) return reply({ error: "The website's local queue is not configured yet." }, 503);
  await ensureOutreachJobsTable(db);
  return currentResult(db, id, request.url);
}

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;
