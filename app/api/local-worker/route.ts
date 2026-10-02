import type { QueueDatabase } from "@/lib/queue-database";
import { env } from "@/lib/runtime-env";
import { ensureLocalJobsTable } from "@/lib/local-jobs";

const reply = (body: unknown, status = 200) =>
  Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

function equalSecret(actual: string, expected: string) {
  if (!actual || !expected) return false;
  let mismatch = actual.length ^ expected.length;
  const max = Math.max(actual.length, expected.length);
  for (let i = 0; i < max; i++) mismatch |= (actual.charCodeAt(i) || 0) ^ (expected.charCodeAt(i) || 0);
  return mismatch === 0;
}

export async function POST(request: Request) {
  const workerSecret = (env as unknown as Record<string, string>).LOCAL_WORKER_TOKEN || process.env.LOCAL_WORKER_TOKEN || "";
  if (!equalSecret(request.headers.get("authorization")?.replace(/^Bearer\s+/i, "") || "", workerSecret)) {
    return reply({ error: "Not authorized." }, 401);
  }
  const db = (env as unknown as { DB?: QueueDatabase }).DB;
  if (!db) return reply({ error: "The local job queue is not configured." }, 503);
  await ensureLocalJobsTable(db);
  let body: { action?: string; id?: string; text?: string; error?: string; newCode?: string };
  try {
    body = await request.json();
  } catch {
    return reply({ error: "Invalid request." }, 400);
  }
  const now = Date.now();
  if (body.action === "rotate_code") {
    if (!/^[A-Za-z0-9_-]{32,128}$/.test(body.newCode || "")) {
      return reply({ error: "The new access code is invalid." }, 400);
    }
    const hash = Array.from(new Uint8Array(await crypto.subtle.digest(
      "SHA-256", new TextEncoder().encode(body.newCode)
    ))).map(byte => byte.toString(16).padStart(2, "0")).join("");
    await db.prepare("CREATE TABLE IF NOT EXISTS laptop_access_code (id INTEGER PRIMARY KEY CHECK (id = 1), code_hash TEXT NOT NULL)").run();
    await db.prepare("INSERT INTO laptop_access_code (id, code_hash) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET code_hash = excluded.code_hash")
      .bind(hash).run();
    return reply({ ok: true });
  }
  if (body.action === "claim") {
    await db.prepare("UPDATE local_jobs SET status='queued', updated_at=? WHERE device_id IS NULL AND status='processing' AND updated_at < ?")
      .bind(now, now - 30 * 60 * 1000).run();
    const job = await db.prepare(
      "UPDATE local_jobs SET status='processing', updated_at=? WHERE id=(SELECT id FROM local_jobs WHERE device_id IS NULL AND status='queued' ORDER BY created_at LIMIT 1) AND device_id IS NULL AND status='queued' RETURNING id, reel_url AS url"
    ).bind(now).first<{ id: string; url: string }>();
    return reply({ job: job || null });
  }
  if (body.action === "finish" && /^[0-9a-f-]{36}$/i.test(body.id || "")) {
    const text = typeof body.text === "string" ? body.text.trim() : "";
    const error = typeof body.error === "string" ? body.error.slice(0, 500) : "";
    if (!text && !error) return reply({ error: "A transcript or error is required." }, 400);
    const result = await db.prepare(
      "UPDATE local_jobs SET status=?, transcript=?, error=?, updated_at=? WHERE id=? AND device_id IS NULL AND status='processing'"
    ).bind(text ? "complete" : "failed", text || null, error || null, now, body.id).run();
    if (!result.meta.changes) return reply({ error: "This job is no longer active." }, 409);
    return reply({ ok: true });
  }
  return reply({ error: "Unknown worker action." }, 400);
}

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;
