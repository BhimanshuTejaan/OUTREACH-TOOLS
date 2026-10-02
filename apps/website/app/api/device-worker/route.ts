import { authenticateDevice, deviceDatabase } from "@/lib/devices";
import { ensureLocalJobsTable } from "@/lib/local-jobs";
import { ensureScanJobsTable } from "@/lib/scan-jobs";
const reply = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
export async function POST(request: Request) {
  const db = deviceDatabase();
  if (!db) return reply({ error: "The device queue is not configured." }, 503);
  const raw = await request.text();
  if (raw.length > 600_000) return reply({ error: "Request too large." }, 413);
  let body: { action?: string; channel?: string; id?: string; text?: string; result?: unknown; error?: string };
  try { body = JSON.parse(raw); } catch { return reply({ error: "Invalid request." }, 400); }
  const id = await authenticateDevice(request, db);
  if (!id) return reply({ error: "Not authorized." }, 401);
  if (body.channel !== "transcribe" && body.channel !== "scan") return reply({ error: "Unsupported job type." }, 400);
  if (body.action !== "claim" && body.action !== "finish") return reply({ error: "Unsupported worker action." }, 422);
  const transcribe = body.channel === "transcribe";
  await (transcribe ? ensureLocalJobsTable(db) : ensureScanJobsTable(db));
  const table = transcribe ? "local_jobs" : "scan_jobs";
  const now = Date.now();
  if (body.action === "claim") {
    await db.prepare(`UPDATE ${table} SET status='failed',error='This request expired. Please submit it again.',updated_at=? WHERE device_id=? AND status='queued' AND created_at<?`)
      .bind(now, id, now - 45 * 60_000).run();
    const fields = transcribe ? "id,reel_url AS url" : "id,kind,input_value AS value";
    const job = await db.prepare(`UPDATE ${table} SET status='processing',updated_at=? WHERE id=(SELECT id FROM ${table} WHERE device_id=? AND status='queued' ORDER BY created_at LIMIT 1) AND device_id=? AND status='queued' RETURNING ${fields}`)
      .bind(now, id, id).first();
    return reply({ job: job || null });
  }
  if (body.action === "finish" && /^[0-9a-f-]{36}$/i.test(body.id || "")) {
    const error = typeof body.error === "string" ? body.error.slice(0, 500) : "";
    const result = transcribe ? (typeof body.text === "string" ? body.text.trim() : "")
      : (body.result && typeof body.result === "object" && !Array.isArray(body.result) ? JSON.stringify(body.result) : "");
    if (!result && !error) return reply({ error: "A result or error is required." }, 400);
    if (result.length > 500_000) return reply({ error: "Result too large." }, 413);
    const column = transcribe ? "transcript" : "result_json";
    const update = await db.prepare(`UPDATE ${table} SET status=?,${column}=?,error=?,updated_at=? WHERE id=? AND device_id=? AND status='processing'`)
      .bind(result ? "complete" : "failed", result || null, error || null, now, body.id, id).run();
    if (!update.meta.changes) return reply({ error: "This job does not belong to this device or is no longer active." }, 409);
    return reply({ ok: true });
  }
  return reply({ error: "Unsupported worker action." }, 400);
}

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;
