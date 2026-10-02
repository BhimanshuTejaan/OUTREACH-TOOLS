import type { QueueDatabase } from "@/lib/queue-database";
import { env } from "@/lib/runtime-env";
import { findDeviceByCode } from "./devices";

// Keep the existing laptop access-code check shared by local transcription and scanning.
async function validLegacyCode(actual: string): Promise<boolean> {
  const db = (env as unknown as { DB?: QueueDatabase }).DB;
  if (db) {
    await db.prepare("CREATE TABLE IF NOT EXISTS laptop_access_code (id INTEGER PRIMARY KEY CHECK (id = 1), code_hash TEXT NOT NULL)").run();
    const saved = await db.prepare("SELECT code_hash FROM laptop_access_code WHERE id = 1")
      .first<{ code_hash: string }>();
    if (saved) {
      const actualHash = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(actual))))
        .map(byte => byte.toString(16).padStart(2, "0")).join("");
      return actualHash.length === saved.code_hash.length &&
        Array.from(actualHash).every((char, index) => char === saved.code_hash[index]);
    }
  }
  const expected = (env as unknown as Record<string, string>).LOCAL_PAIR_CODE || process.env.LOCAL_PAIR_CODE || "";
  if (!expected || actual.length !== expected.length) return false;
  const a = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(actual)));
  const b = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(expected)));
  return a.every((value, index) => value === b[index]);
}

export async function laptopTarget(actual: string): Promise<{ deviceId: string | null; online: boolean } | null> {
  const device = await findDeviceByCode(actual);
  if (device) return device;
  return await validLegacyCode(actual) ? { deviceId: null, online: true } : null;
}
export async function validLaptopCode(actual: string): Promise<boolean> {
  return !!await laptopTarget(actual);
}
