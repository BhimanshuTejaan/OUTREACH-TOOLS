import { index, integer, sqliteTable, text } from "drizzle-orm/sqlite-core";

export const localJobs = sqliteTable("local_jobs", {
  id: text("id").primaryKey(),
  reelUrl: text("reel_url").notNull(),
  status: text("status").notNull(),
  transcript: text("transcript"),
  error: text("error"),
  createdAt: integer("created_at").notNull(),
  updatedAt: integer("updated_at").notNull(),
}, (table) => [index("local_jobs_status_created_idx").on(table.status, table.createdAt)]);
