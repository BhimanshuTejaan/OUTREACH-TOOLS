import { createClient, type Client, type InValue, type ResultSet } from "@libsql/client";

// Preserve the SQLite statements and atomic UPDATE ... RETURNING job claims
// used by the working D1 routes. Only the storage transport changes.
export class QueueStatement {
  constructor(readonly client: Client, readonly sql: string, readonly args: InValue[] = []) {}

  bind(...values: unknown[]) {
    return new QueueStatement(this.client, this.sql, values.map(value => {
      if (value === null || typeof value === "string" || typeof value === "number" || typeof value === "bigint") return value;
      if (value instanceof ArrayBuffer || value instanceof Uint8Array) return value;
      throw new TypeError("Unsupported SQL parameter.");
    }));
  }

  private execute() { return this.client.execute({ sql: this.sql, args: this.args }); }

  async first<T = Record<string, unknown>>(column?: string): Promise<T | null> {
    const result = await this.execute();
    const row = result.rows[0];
    if (!row) return null;
    return (column ? row[column] : { ...row }) as T;
  }

  async all<T = Record<string, unknown>>() {
    const result = await this.execute();
    return { results: result.rows.map(row => ({ ...row }) as T), success: true, meta: metadata(result) };
  }

  async run() {
    const result = await this.execute();
    return { success: true, meta: metadata(result) };
  }
}

function metadata(result: ResultSet) {
  return { changes: result.rowsAffected, last_row_id: Number(result.lastInsertRowid ?? 0) };
}

export class QueueDatabase {
  constructor(readonly client: Client) {}
  prepare(sql: string) { return new QueueStatement(this.client, sql); }
}

let cached: { url: string; authToken: string | undefined; db: QueueDatabase } | undefined;

export function queueDatabase(): QueueDatabase | undefined {
  const url = process.env.TURSO_DATABASE_URL;
  if (!url) return undefined;
  const authToken = process.env.TURSO_AUTH_TOKEN;
  // Files are useful for local regression tests, never durable Vercel storage.
  if (process.env.VERCEL && !/^(libsql|https):\/\//.test(url)) {
    throw new Error("Vercel requires a remote TURSO_DATABASE_URL; local database files are not supported.");
  }
  if (process.env.VERCEL && !authToken) throw new Error("TURSO_AUTH_TOKEN is required on Vercel.");
  if (!cached || cached.url !== url || cached.authToken !== authToken) {
    cached?.db.client.close();
    cached = { url, authToken, db: new QueueDatabase(createClient({ url, authToken, intMode: "number" })) };
  }
  return cached.db;
}
