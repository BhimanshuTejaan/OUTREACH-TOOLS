import type { QueueDatabase } from "@/lib/queue-database";
export async function ensureOutreachJobsTable(db: QueueDatabase) {
  await db.prepare(
    "CREATE TABLE IF NOT EXISTS outreach_jobs (id TEXT PRIMARY KEY NOT NULL, media_url TEXT NOT NULL, mode TEXT NOT NULL, transcript_job TEXT, scan_job TEXT, transcript_error TEXT, scan_error TEXT, result_json TEXT, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL)"
  ).run();
}
