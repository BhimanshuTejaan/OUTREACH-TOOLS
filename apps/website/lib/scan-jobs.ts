import type { QueueDatabase } from "@/lib/queue-database";
import { ensureDeviceColumn } from "./devices";
export async function ensureScanJobsTable(db: QueueDatabase) {
  await db.prepare(
    "CREATE TABLE IF NOT EXISTS scan_jobs (id TEXT PRIMARY KEY NOT NULL, kind TEXT NOT NULL, input_value TEXT NOT NULL, status TEXT NOT NULL, result_json TEXT, error TEXT, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL)"
  ).run();
  await ensureDeviceColumn(db, "scan_jobs");
  await db.prepare(
    "CREATE INDEX IF NOT EXISTS scan_jobs_status_created_idx ON scan_jobs (status, created_at)"
  ).run();
}
