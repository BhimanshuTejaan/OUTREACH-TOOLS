import type { QueueDatabase } from "@/lib/queue-database";
import { env } from "@/lib/runtime-env";
import { laptopTarget } from "@/lib/local-access";
import { ensureScanJobsTable } from "@/lib/scan-jobs";

const reply = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
const profileName = /^[a-zA-Z0-9._]{1,30}$/;
const mediaPath = /^\/(reel|reels|p)\/([A-Za-z0-9_-]+)\/?$/i;

function normalizeProfile(value: string): string | null {
  const trimmed = value.trim().replace(/^@/, "");
  if (profileName.test(trimmed) && !["p", "reel", "reels", "stories", "explore", "accounts", "direct", "about"].includes(trimmed.toLowerCase())) return trimmed.toLowerCase();
  try {
    const url = new URL(trimmed);
    if (url.protocol !== "https:" || !["instagram.com", "www.instagram.com"].includes(url.hostname) || url.port || url.username || url.password) return null;
    const name = url.pathname.replace(/^\//, "").replace(/\/$/, "");
    return profileName.test(name) && !["p", "reel", "reels", "stories", "explore", "accounts", "direct", "about"].includes(name.toLowerCase()) ? name.toLowerCase() : null;
  } catch { return null; }
}

function normalizeMedia(value: string): string | null {
  try {
    const url = new URL(value.trim());
    const match = mediaPath.exec(url.pathname);
    if (url.protocol !== "https:" || !["instagram.com", "www.instagram.com", "m.instagram.com"].includes(url.hostname) || url.port || url.username || url.password || !match) return null;
    return `https://www.instagram.com/${match[1].toLowerCase() === "p" ? "p" : "reel"}/${match[2]}/`;
  } catch { return null; }
}

export async function POST(request: Request) {
  if (request.headers.get("origin") && request.headers.get("origin") !== new URL(request.url).origin) return reply({ error: "Request origin not allowed." }, 403);
  const raw = await request.text();
  if (raw.length > 4096) return reply({ error: "The link is too long." }, 400);
  let body: { kind?: string; value?: string; accessCode?: string };
  try { body = JSON.parse(raw); } catch { return reply({ error: "Enter an Instagram profile or post link." }, 400); }
  const kind = body.kind === "outreach" ? "outreach" : body.kind === "profile" ? "profile" : null;
  if (!kind) return reply({ error: "Choose a valid scan type." }, 400);
  const value = kind === "profile" ? normalizeProfile(body.value || "") : normalizeMedia(body.value || "");
  if (!value) return reply({ error: kind === "profile" ? "Enter an Instagram username or profile URL." : "Enter an Instagram Reel or post URL, not a profile URL." }, 400);
  const target = await laptopTarget(body.accessCode || "");
  if (!target) return reply({ error: "That laptop access code is incorrect. Copy the code shown in your laptop app." }, 403);
  if (!target.online) return reply({ error: "Your computer is offline. Start Outreach Machine on your PC and try again." }, 409);
  const db = (env as unknown as { DB?: QueueDatabase }).DB;
  if (!db) return reply({ error: "The website's local queue is not configured yet." }, 503);
  await ensureScanJobsTable(db);
  const now = Date.now();
  await db.prepare("DELETE FROM scan_jobs WHERE created_at < ?").bind(now - 24 * 60 * 60 * 1000).run();
  const id = crypto.randomUUID();
  await db.prepare("INSERT INTO scan_jobs (id,kind,input_value,status,created_at,updated_at,device_id) VALUES (?,?,?,'queued',?,?,?)")
    .bind(id, kind, value, now, now, target.deviceId).run();
  return reply({ job: id, status: "queued" }, 202);
}

export async function GET(request: Request) {
  const id = new URL(request.url).searchParams.get("job") || "";
  if (!/^[0-9a-f-]{36}$/i.test(id)) return reply({ error: "This scan request has expired." }, 400);
  const db = (env as unknown as { DB?: QueueDatabase }).DB;
  if (!db) return reply({ error: "The website's local queue is not configured yet." }, 503);
  await ensureScanJobsTable(db);
  const row = await db.prepare("SELECT status,result_json,error FROM scan_jobs WHERE id=? AND created_at>?")
    .bind(id, Date.now() - 24 * 60 * 60 * 1000).first<{ status: string; result_json: string | null; error: string | null }>();
  if (!row) return reply({ error: "This scan request has expired." }, 404);
  if (row.status === "complete") {
    try { return reply({ status: "complete", result: JSON.parse(row.result_json || "{}") }); }
    catch { return reply({ error: "Could not read the scan result." }, 502); }
  }
  if (row.status === "failed") return reply({ status: "failed", error: row.error || "The laptop could not finish this scan." }, 422);
  return reply({ pending: true, status: row.status });
}

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;
