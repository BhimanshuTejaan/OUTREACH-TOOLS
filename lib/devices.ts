import type { QueueDatabase } from "@/lib/queue-database";
import { env } from "@/lib/runtime-env";

export const DEVICE_ONLINE_MS = 35_000;
export const deviceIdPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
export function deviceDatabase() { return (env as unknown as { DB?: QueueDatabase }).DB; }
export async function digest(value: string) {
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value))))
    .map(byte => byte.toString(16).padStart(2, "0")).join("");
}
export function equalHash(a: string, b: string) {
  if (a.length !== b.length) return false;
  let mismatch = 0;
  for (let index = 0; index < a.length; index++) mismatch |= a.charCodeAt(index) ^ b.charCodeAt(index);
  return mismatch === 0;
}
export function normalizeDeviceCode(code: string) { return code.replace(/[\s-]/g, "").toUpperCase(); }
export const deviceCodePattern = /^[A-HJ-NP-Z2-9]{20}$/;
export async function ensureDevices(db: QueueDatabase) {
  await db.prepare("CREATE TABLE IF NOT EXISTS devices (id TEXT PRIMARY KEY NOT NULL, token_hash TEXT NOT NULL, code_hash TEXT UNIQUE NOT NULL, app_version TEXT NOT NULL, last_seen INTEGER NOT NULL, ready INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL)").run();
  await db.prepare("CREATE TABLE IF NOT EXISTS device_registration_limits (bucket TEXT PRIMARY KEY NOT NULL, count INTEGER NOT NULL, expires_at INTEGER NOT NULL)").run();
}
export async function ensureDeviceColumn(db: QueueDatabase, table: "local_jobs" | "scan_jobs") {
  const columns = await db.prepare(`PRAGMA table_info(${table})`).all<{ name: string }>();
  if (!columns.results.some(column => column.name === "device_id")) {
    try { await db.prepare(`ALTER TABLE ${table} ADD COLUMN device_id TEXT`).run(); }
    catch (error) {
      const retry = await db.prepare(`PRAGMA table_info(${table})`).all<{ name: string }>();
      if (!retry.results.some(column => column.name === "device_id")) throw error;
    }
  }
  await db.prepare(`CREATE INDEX IF NOT EXISTS ${table}_device_status_idx ON ${table} (device_id,status,created_at)`).run();
}
export async function authenticateDevice(request: Request, db: QueueDatabase) {
  const match = /^Bearer ([0-9a-f-]{36})\.([A-Za-z0-9_-]{43,128})$/i.exec(request.headers.get("authorization") || "");
  if (!match || !deviceIdPattern.test(match[1])) return null;
  await ensureDevices(db);
  const row = await db.prepare("SELECT id,token_hash FROM devices WHERE id=?").bind(match[1]).first<{ id: string; token_hash: string }>();
  return row && equalHash(await digest(match[2]), row.token_hash) ? row.id : null;
}
export async function findDeviceByCode(code: string) {
  const normalized = normalizeDeviceCode(code);
  if (!deviceCodePattern.test(normalized)) return null;
  const db = deviceDatabase();
  if (!db) return null;
  await ensureDevices(db);
  const row = await db.prepare("SELECT id,last_seen,ready FROM devices WHERE code_hash=?")
    .bind(await digest(normalized)).first<{ id: string; last_seen: number; ready: number }>();
  return row ? { deviceId: row.id, online: row.ready === 1 && Date.now() - row.last_seen < DEVICE_ONLINE_MS } : null;
}
