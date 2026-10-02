import { readFile } from "node:fs/promises";
import { configuredClient, setup } from "./database-setup.mjs";

// Run locally, never via a public API or deployment build.
const file = process.argv[2] || "migration-private/access-state.json";
const snapshot = JSON.parse(await readFile(file, "utf8"));
if (snapshot.version !== 1 || !Array.isArray(snapshot.devices) || !Array.isArray(snapshot.laptop_access_code)) throw new Error("Invalid access-state export.");
const statements = [];
const hash = /^[0-9a-f]{64}$/;
for (const row of snapshot.devices) {
  if (!/^[0-9a-f-]{36}$/i.test(row.id) || !hash.test(row.token_hash) || !hash.test(row.code_hash)
    || typeof row.app_version !== "string" || !Number.isSafeInteger(row.created_at)) throw new Error("Invalid device record.");
  statements.push({
    sql: "INSERT INTO devices (id,token_hash,code_hash,app_version,last_seen,ready,created_at) VALUES (?,?,?,?,0,0,?)",
    args: [row.id, row.token_hash, row.code_hash, row.app_version, row.created_at],
  });
}
for (const row of snapshot.laptop_access_code) {
  if (row.id !== 1 || !hash.test(row.code_hash)) throw new Error("Invalid legacy access-code record.");
  statements.push({ sql: "INSERT INTO laptop_access_code (id,code_hash) VALUES (1,?)", args: [row.code_hash] });
}
const client = configuredClient();
try {
  await setup(client);
  const existing = await client.execute("SELECT (SELECT COUNT(*) FROM devices)+(SELECT COUNT(*) FROM laptop_access_code) AS count");
  if (Number(existing.rows[0].count)) throw new Error("Access records already exist. Refusing to overwrite them; use a fresh migration database.");
  if (statements.length) await client.batch(statements, "write");
  console.log("Imported " + snapshot.devices.length + " device identities and " + snapshot.laptop_access_code.length + " legacy access-code record. Restarted devices must heartbeat before appearing online.");
} finally { client.close(); }
