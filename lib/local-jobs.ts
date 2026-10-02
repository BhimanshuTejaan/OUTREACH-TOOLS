import type { QueueDatabase } from "@/lib/queue-database";
import { ensureDeviceColumn } from "./devices";
export async function ensureLocalJobsTable(db: QueueDatabase) {
  await db.prepare(
    "CREATE TABLE IF NOT EXISTS local_jobs (id TEXT PRIMARY KEY NOT NULL, reel_url TEXT NOT NULL, status TEXT NOT NULL, transcript TEXT, error TEXT, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL)"
  ).run();
  await ensureDeviceColumn(db, "local_jobs");
  await db.prepare(
    "CREATE INDEX IF NOT EXISTS local_jobs_status_created_idx ON local_jobs (status, created_at)"
  ).run();
}
