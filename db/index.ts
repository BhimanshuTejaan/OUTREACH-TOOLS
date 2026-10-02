import { drizzle } from "drizzle-orm/libsql";
import { queueDatabase } from "@/lib/queue-database";
import * as schema from "./schema";

export function getDb() {
  const db = queueDatabase();
  if (!db) throw new Error("TURSO_DATABASE_URL is not configured.");
  return drizzle(db.client, { schema });
}
