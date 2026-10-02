import { createClient } from "@libsql/client";
import { readFile } from "node:fs/promises";

export function configuredClient() {
  const url = process.env.TURSO_DATABASE_URL;
  if (!url) throw new Error("Set TURSO_DATABASE_URL first.");
  if (/^(libsql|https):\/\//.test(url) && !process.env.TURSO_AUTH_TOKEN) throw new Error("Set TURSO_AUTH_TOKEN first.");
  return createClient({ url, authToken: process.env.TURSO_AUTH_TOKEN, intMode: "number" });
}

export async function setup(client) {
  const sql = await readFile(new URL("../db/setup.sql", import.meta.url), "utf8");
  await client.batch(sql.split(";").map(sql => sql.trim()).filter(Boolean), "write");
}

if (process.argv[1]?.endsWith("database-setup.mjs")) {
  const client = configuredClient();
  try { await setup(client); console.log("Database tables and indexes are ready."); }
  finally { client.close(); }
}
