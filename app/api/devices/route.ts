import { authenticateDevice, deviceCodePattern, deviceDatabase, deviceIdPattern, digest, ensureDevices, equalHash, normalizeDeviceCode } from "@/lib/devices";
const reply = (body: unknown, status = 200) => Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

export async function POST(request: Request) {
  const db = deviceDatabase();
  if (!db) return reply({ error: "Device registration is not configured." }, 503);
  const raw = await request.text();
  if (raw.length > 4096) return reply({ error: "Request too large." }, 413);
  let body: { action?: string; device_id?: string; device_token?: string; access_code?: string; app_version?: string; ready?: boolean };
  try { body = JSON.parse(raw); } catch { return reply({ error: "Invalid request." }, 400); }
  await ensureDevices(db);
  const now = Date.now();
  const code = normalizeDeviceCode(typeof body.access_code === "string" ? body.access_code : "");
  if (body.action === "register") {
    if (!deviceIdPattern.test(body.device_id || "") || !/^[A-Za-z0-9_-]{43,128}$/.test(body.device_token || "")
      || !deviceCodePattern.test(code) || !/^[a-zA-Z0-9._-]{1,32}$/.test(body.app_version || "")) {
      return reply({ error: "Invalid device registration." }, 400);
    }
    const tokenHash = await digest(body.device_token!);
    const existing = await db.prepare("SELECT token_hash,code_hash FROM devices WHERE id=?").bind(body.device_id)
      .first<{ token_hash: string; code_hash: string }>();
    if (existing) {
      if (!equalHash(existing.token_hash, tokenHash)) return reply({ error: "Device identity already registered." }, 409);
      return reply({ ok: true, registered: true });
    }
    // Registration has no shared desktop secret. Bound anonymous device creation.
    const ip = (process.env.VERCEL ? request.headers.get("x-vercel-forwarded-for") || request.headers.get("x-forwarded-for") : request.headers.get("CF-Connecting-IP"))?.split(",")[0]?.trim() || "local";
    const buckets = [["ip:" + await digest(ip) + ":" + Math.floor(now / 3_600_000), 20],
      ["day:" + Math.floor(now / 86_400_000), 1000]] as const;
    await db.prepare("DELETE FROM device_registration_limits WHERE expires_at<?").bind(now).run();
    for (const [bucket, limit] of buckets) {
      const count = await db.prepare("INSERT INTO device_registration_limits (bucket,count,expires_at) VALUES (?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=count+1 RETURNING count")
        .bind(bucket, now + 86_400_000).first<{ count: number }>();
      if (!count || count.count > limit) return reply({ error: "Registration limit reached. Please try again later." }, 429);
    }
    try {
      await db.prepare("INSERT INTO devices (id,token_hash,code_hash,app_version,last_seen,ready,created_at) VALUES (?,?,?,?,?,0,?)")
        .bind(body.device_id, tokenHash, await digest(code), body.app_version, now, now).run();
    } catch { return reply({ error: "Device registration conflicted. Please retry." }, 409); }
    return reply({ ok: true, registered: true }, 201);
  }
  const id = await authenticateDevice(request, db);
  if (!id) return reply({ error: "Not authorized." }, 401);
  if (body.action === "heartbeat") {
    await db.prepare("UPDATE devices SET last_seen=?,ready=? WHERE id=?").bind(now, body.ready === true ? 1 : 0, id).run();
    return reply({ ok: true });
  }
  if (body.action === "disconnect") {
    await db.prepare("UPDATE devices SET last_seen=0,ready=0 WHERE id=?").bind(id).run();
    return reply({ ok: true });
  }
  if (body.action === "rotate_code") {
    if (!deviceCodePattern.test(code)) return reply({ error: "Invalid access code." }, 400);
    try { await db.prepare("UPDATE devices SET code_hash=? WHERE id=?").bind(await digest(code), id).run(); }
    catch { return reply({ error: "Code conflict. Please generate another code." }, 409); }
    return reply({ ok: true });
  }
  return reply({ error: "Unknown device action." }, 400);
}

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;
