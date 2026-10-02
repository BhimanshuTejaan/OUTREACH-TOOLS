import type { QueueDatabase } from "@/lib/queue-database";
import { env } from "@/lib/runtime-env";
import { ensureScanJobsTable } from "@/lib/scan-jobs";

const reply = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

function equalSecret(actual: string, expected: string) {
  if (!actual || !expected) return false;
  let mismatch = actual.length ^ expected.length;
  const max = Math.max(actual.length, expected.length);
  for (let i = 0; i < max; i++) mismatch |= (actual.charCodeAt(i) || 0) ^ (expected.charCodeAt(i) || 0);
  return mismatch === 0;
}

export async function POST(request: Request) {
  const secret = (env as unknown as Record<string, string>).LOCAL_WORKER_TOKEN || process.env.LOCAL_WORKER_TOKEN || "";
  if (!equalSecret(request.headers.get("authorization")?.replace(/^Bearer\s+/i, "") || "", secret)) return reply({ error: "Not authorized." }, 401);
  const db = (env as unknown as { DB?: QueueDatabase }).DB;
  if (!db) return reply({ error: "The local job queue is not configured." }, 503);
  await ensureScanJobsTable(db);
  let body: { action?: string; id?: string; result?: unknown; error?: string };
  try { body = await request.json(); } catch { return reply({ error: "Invalid request." }, 400); }
  const now = Date.now();
  if (body.action === "claim") {
    await db.prepare("UPDATE scan_jobs SET status='queued',updated_at=? WHERE device_id IS NULL AND status='processing' AND updated_at<?")
      .bind(now, now - 30 * 60 * 1000).run();
    const job = await db.prepare(
      "UPDATE scan_jobs SET status='processing',updated_at=? WHERE id=(SELECT id FROM scan_jobs WHERE device_id IS NULL AND status='queued' ORDER BY created_at LIMIT 1) AND device_id IS NULL AND status='queued' RETURNING id,kind,input_value AS value"
    ).bind(now).first<{ id: string; kind: string; value: string }>();
    return reply({ job: job || null });
  }
  if (body.action === "finish" && /^[0-9a-f-]{36}$/i.test(body.id || "")) {
    const result = body.result && typeof body.result === "object" ? JSON.stringify(body.result) : "";
    const error = typeof body.error === "string" ? body.error.slice(0, 500) : "";
    if (!result && !error) return reply({ error: "A result or error is required." }, 400);
    if (result.length > 500_000) return reply({ error: "Scan result is too large." }, 413);
    const update = await db.prepare("UPDATE scan_jobs SET status=?,result_json=?,error=?,updated_at=? WHERE id=? AND device_id IS NULL AND status='processing'")
      .bind(result ? "complete" : "failed", result || null, error || null, now, body.id).run();
    if (!update.meta.changes) return reply({ error: "This job is no longer active." }, 409);
    return reply({ ok: true });
  }
  return reply({ error: "Unknown worker action." }, 400);
}

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;
