import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { randomBytes, randomUUID, createHmac } from "node:crypto";
import { spawn, spawnSync } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { createClient } from "@libsql/client";

const port = 8926;
const origin = `http://127.0.0.1:${port}`;
const localCode = randomBytes(24).toString("base64url");
const workerToken = randomBytes(32).toString("base64url");
const apifyToken = randomBytes(32).toString("base64url");
const url = "https://www.instagram.com/reel/DdtsD7JKvlK/";
const databaseUrl = `file:.test-runtime/compatibility-${randomUUID()}.db`;
let server;
let serverLog = "";
const config = { ...process.env, TURSO_DATABASE_URL: databaseUrl, TURSO_AUTH_TOKEN: "", LOCAL_PAIR_CODE: localCode,
  LOCAL_WORKER_TOKEN: workerToken, APIFY_API_TOKEN: apifyToken, NEXT_TELEMETRY_DISABLED: "1",
  NODE_OPTIONS: `--require "${path.resolve("tests/apify-fixture.cjs").replaceAll("\\", "/")}"` };
delete config.VERCEL;

async function start() {
  server = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start", "--hostname", "127.0.0.1", "--port", String(port)], { env: config, stdio: ["ignore", "pipe", "pipe"], windowsHide: true });
  server.stdout.on("data", data => { serverLog += data; });
  server.stderr.on("data", data => { serverLog += data; });
  for (let index = 0; index < 100; index++) {
    if (server.exitCode !== null) throw new Error("Local server failed to start: " + serverLog);
    try { if ((await fetch(origin)).ok) return; } catch {}
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error("Local server did not start.");
}
async function stop() {
  if (!server || server.exitCode !== null) return;
  const done = new Promise(resolve => server.once("exit", resolve));
  server.kill(); await done;
}
async function request(route, body, token, extraHeaders = {}) {
  const response = await fetch(origin + route, body === undefined ? {} : { method: "POST", headers: {
    "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token } : {}), ...extraHeaders,
  }, body: JSON.stringify(body) });
  return { status: response.status, data: await response.json() };
}
const fixture = {
  username: "fixture_creator", report: "ACCOUNT\n@fixture_creator\nRECENT\n12 posts", profile: {
    followers_count: 1142, following_count: 513, posts_count: 573, verified: false, business: false,
    category: "Education", biography: "Full biography 🏋️", full_name: "Fixture Creator", highlight_count: 22,
    highlight_visible_count: 22, highlight_collection_status: "complete", external_links: ["https://example.com"],
  }, posts: Array.from({ length: 12 }, (_, index) => ({ id: String(index), shortcode: "fixture" + index,
    url: `https://www.instagram.com/p/fixture${index}/`, published_at: `2026-09-${String(28-index).padStart(2,"0")}T12:00:00Z`,
    type: index % 3 ? "IMAGE" : "REEL", caption: "Full caption with punctuation and emojis 💪", likes: 13 + index,
    comments: index, views: index % 3 ? null : 1142 + index, recency_role: index === 11 ? "pinned" : "recent" })),
  highlights: Array.from({ length: 22 }, (_, index) => ({ id: String(index), title: `Highlight ${index}`, cover_url: null, item_count: null, order: index })),
  analytics: { reels_count: 4, carousels_count: 0, images_count: 8, posts_per_week: 1.9,
    likes: { median: 18 }, comments: { median: 5 }, reel_views: { median: 1145 } },
  scan_metadata: { status: "success_with_limitations" }, target_media: { url, likes: 21, comments: 3, views: 1500,
    plays: 1500, duration_seconds: 22, type: "REEL", caption: "Full target caption", pinned: false }, owner_resolution_ms: 850,
};

before(async () => { await mkdir(".test-runtime", { recursive: true }); await start(); });
after(async () => { await stop(); });

test("all three existing pages and favicon render", async () => {
  for (const route of ["/", "/instagram-scraper", "/outreach-machine", "/favicon.svg"]) assert.equal((await fetch(origin + route)).status, 200);
});

test("validation, origin guard, worker authentication and hidden Apify are preserved", async () => {
  assert.equal((await request("/api/transcribe", { url: "bad" })).status, 400);
  assert.equal((await request("/api/scan", { kind: "profile", value: "fixture_creator", accessCode: "wrong" })).status, 403);
  assert.equal((await request("/api/outreach", { url, accessCode: "wrong" })).status, 403);
  assert.equal((await request("/api/transcribe", { url, accessCode: localCode }, null, { Origin: "https://other.example" })).status, 403);
  assert.equal((await request("/api/local-worker", { action: "claim" }, "wrong")).status, 401);
  assert.equal((await request("/api/scan-worker", { action: "claim" }, "wrong")).status, 401);
  for (const route of ["/api/transcribe", "/api/outreach"]) assert.equal((await request(route, { url, mode: "apify", accessCode: localCode })).status, 403);
});

test("legacy standalone transcription and profile scan retain exact results", async () => {
  const started = await request("/api/transcribe", { url, accessCode: localCode }); assert.equal(started.status, 202);
  const job = (await request("/api/local-worker", { action: "claim" }, workerToken)).data.job;
  assert.equal(started.data.job, "local." + job.id); assert.equal(job.url, url);
  assert.equal((await request("/api/local-worker", { action: "finish", id: job.id, text: "Full test transcript 💪" }, workerToken)).status, 200);
  assert.deepEqual((await request("/api/transcribe?job=" + started.data.job)).data, { text: "Full test transcript 💪" });
  const scan = await request("/api/scan", { kind: "profile", value: "https://www.instagram.com/fixture_creator/", accessCode: localCode });
  const scanJob = (await request("/api/scan-worker", { action: "claim" }, workerToken)).data.job;
  assert.equal(scanJob.id, scan.data.job); assert.equal(scanJob.kind, "profile"); assert.equal(scanJob.value, "fixture_creator");
  await request("/api/scan-worker", { action: "finish", id: scanJob.id, result: fixture }, workerToken);
  assert.deepEqual((await request("/api/scan?job=" + scan.data.job)).data, { status: "complete", result: fixture });
});

test("Outreach queues both branches, preserves complete structured output and caches it", async () => {
  const response = await request("/api/outreach", { url, accessCode: localCode, wait: false }); assert.equal(response.status, 202);
  assert.equal(response.data.poll_url, "/api/outreach?job=" + response.data.job);
  const [transcript, scan] = await Promise.all([
    request("/api/local-worker", { action: "claim" }, workerToken), request("/api/scan-worker", { action: "claim" }, workerToken),
  ]);
  assert.equal(scan.data.job.kind, "outreach"); assert.equal(transcript.data.job.url, url);
  await Promise.all([
    request("/api/local-worker", { action: "finish", id: transcript.data.job.id, text: "Complete target transcript." }, workerToken),
    request("/api/scan-worker", { action: "finish", id: scan.data.job.id, result: fixture }, workerToken),
  ]);
  const result = await request(response.data.poll_url); assert.equal(result.status, 200);
  assert.equal(result.data.status, "success"); assert.equal(result.data.followers, 1142); assert.equal(result.data.highlights.count, 22);
  assert.deepEqual(result.data.profile, fixture.profile); assert.deepEqual(result.data.highlights.items, fixture.highlights);
  assert.deepEqual(result.data.performance, fixture.analytics); assert.deepEqual(result.data.target_media, fixture.target_media);
  assert.equal(result.data.recent_content.length, 11); assert.equal(result.data.pinned_or_out_of_sequence.length, 1);
  assert.equal(result.data.transcript, "Complete target transcript."); assert.ok(result.data.context.includes("Complete target transcript."));
  assert.deepEqual((await request(response.data.poll_url)).data, result.data);
});

test("Outreach partial failures preserve the successful branch", async () => {
  const start = await request("/api/outreach", { url, accessCode: localCode, wait: false });
  const t = (await request("/api/local-worker", { action: "claim" }, workerToken)).data.job;
  const s = (await request("/api/scan-worker", { action: "claim" }, workerToken)).data.job;
  await request("/api/local-worker", { action: "finish", id: t.id, text: "Transcript survives." }, workerToken);
  await request("/api/scan-worker", { action: "finish", id: s.id, error: "Instagram temporarily unavailable." }, workerToken);
  const result = await request(start.data.poll_url);
  assert.equal(result.data.status, "partial"); assert.equal(result.data.transcript, "Transcript survives.");
  assert.equal(result.data.errors.scan, "Instagram temporarily unavailable."); assert.equal(result.data.profile, null);
});

test("default Outreach wait returns the same complete response", async () => {
  const pending = request("/api/outreach", { url, accessCode: localCode });
  let jobs;
  for (let attempt = 0; attempt < 100; attempt++) {
    const [t, s] = await Promise.all([request("/api/local-worker", { action: "claim" }, workerToken), request("/api/scan-worker", { action: "claim" }, workerToken)]);
    jobs ||= { t: null, s: null }; jobs.t ||= t.data.job; jobs.s ||= s.data.job;
    if (jobs.t && jobs.s) break;
    await new Promise(resolve => setTimeout(resolve, 10));
  }
  assert.ok(jobs.t && jobs.s);
  await Promise.all([request("/api/local-worker", { action: "finish", id: jobs.t.id, text: "Default wait transcript." }, workerToken),
    request("/api/scan-worker", { action: "finish", id: jobs.s.id, result: fixture }, workerToken)]);
  const result = await pending; assert.equal(result.status, 200); assert.equal(result.data.status, "success");
  assert.equal(result.data.transcript, "Default wait transcript.");
});

test("per-device identity, heartbeat, isolation and atomic concurrent claims", async () => {
  const devices = Array.from({ length: 2 }, (_, index) => ({ id: randomUUID(), token: randomBytes(32).toString("base64url"), code: (index ? "BC" : "AB").repeat(10) }));
  for (const device of devices) {
    const payload = { action: "register", device_id: device.id, device_token: device.token, access_code: device.code, app_version: "test" };
    assert.equal((await request("/api/devices", payload)).status, 201);
    assert.equal((await request("/api/devices", payload)).status, 200);
    assert.equal((await request("/api/devices", { action: "heartbeat", ready: true }, device.id + "." + device.token)).status, 200);
  }
  const a = devices[0], b = devices[1];
  const job = await request("/api/transcribe", { url, accessCode: a.code }); assert.equal(job.status, 202);
  const authA = a.id + "." + a.token, authB = b.id + "." + b.token;
  assert.equal((await request("/api/device-worker", { action: "claim", channel: "transcribe" }, authB)).data.job, null);
  const claims = await Promise.all(Array.from({ length: 4 }, () => request("/api/device-worker", { action: "claim", channel: "transcribe" }, authA)));
  const claimed = claims.filter(result => result.data.job); assert.equal(claimed.length, 1);
  const id = claimed[0].data.job.id;
  assert.equal((await request("/api/device-worker", { action: "finish", channel: "transcribe", id, text: "wrong owner" }, authB)).status, 409);
  assert.equal((await request("/api/device-worker", { action: "finish", channel: "transcribe", id, text: "correct owner" }, authA)).status, 200);
  assert.equal((await request("/api/transcribe?job=" + job.data.job)).data.text, "correct owner");
  const newCode = "CD".repeat(10);
  assert.equal((await request("/api/devices", { action: "rotate_code", access_code: newCode }, authA)).status, 200);
  assert.equal((await request("/api/scan", { kind: "profile", value: "fixture_creator", accessCode: a.code })).status, 403);
  const scan = await request("/api/scan", { kind: "profile", value: "fixture_creator", accessCode: newCode }); assert.equal(scan.status, 202);
  const scanJob = (await request("/api/device-worker", { action: "claim", channel: "scan" }, authA)).data.job;
  await request("/api/device-worker", { action: "finish", channel: "scan", id: scanJob.id, result: fixture }, authA);
  assert.deepEqual((await request("/api/scan?job=" + scan.data.job)).data.result, fixture);
  await request("/api/devices", { action: "disconnect" }, authA);
  assert.equal((await request("/api/transcribe", { url, accessCode: newCode })).status, 409);
});

test("legacy code rotation and queued results survive a server restart", async () => {
  const newCode = randomBytes(32).toString("base64url");
  assert.equal((await request("/api/local-worker", { action: "rotate_code", newCode }, workerToken)).status, 200);
  assert.equal((await request("/api/transcribe", { url, accessCode: localCode })).status, 403);
  const queued = await request("/api/transcribe", { url, accessCode: newCode }); assert.equal(queued.status, 202);
  await stop(); await start();
  const claim = (await request("/api/local-worker", { action: "claim" }, workerToken)).data.job;
  assert.equal(queued.data.job, "local." + claim.id);
  await request("/api/local-worker", { action: "finish", id: claim.id, text: "Persistent result." }, workerToken);
  await stop(); await start();
  assert.equal((await request("/api/transcribe?job=" + queued.data.job)).data.text, "Persistent result.");
  assert.equal((await request("/api/scan", { kind: "profile", value: "fixture_creator", accessCode: newCode })).status, 202);
});

test("existing signed Apify result route works without a paid request", async () => {
  const value = "fixtureRun." + Date.now();
  const job = value + "." + createHmac("sha256", apifyToken).update(value).digest("hex");
  assert.deepEqual((await request("/api/transcribe?job=" + job)).data, { text: "Existing Apify transcript fixture." });
});

test("private migration imports every identity and refuses an overwrite", async () => {
  let file = "migration-private/access-state.json";
  let snapshot;
  try { snapshot = JSON.parse(await readFile(file, "utf8")); } catch (error) {
    if (error.code !== "ENOENT") throw error;
    file = ".test-runtime/access-fixture.json";
    snapshot = { version: 1, devices: [{ id: randomUUID(), token_hash: "a".repeat(64), code_hash: "b".repeat(64), app_version: "test", created_at: Date.now() }],
      laptop_access_code: [{ id: 1, code_hash: "c".repeat(64) }] };
    await writeFile(file, JSON.stringify(snapshot));
  }
  const url = `file:.test-runtime/import-${randomUUID()}.db`;
  const invoke = () => spawnSync(process.execPath, ["scripts/import-access.mjs", file], { env: { ...process.env, TURSO_DATABASE_URL: url, TURSO_AUTH_TOKEN: "" }, encoding: "utf8", windowsHide: true });
  assert.equal(invoke().status, 0);
  const client = createClient({ url });
  try {
    const devices = await client.execute("SELECT id,token_hash,code_hash,app_version,created_at,last_seen,ready FROM devices");
    assert.equal(devices.rows.length, snapshot.devices.length);
    for (const row of snapshot.devices) {
      const imported = devices.rows.find(item => item.id === row.id);
      assert.equal(imported.token_hash, row.token_hash); assert.equal(imported.code_hash, row.code_hash);
      assert.equal(imported.ready, 0); assert.equal(imported.last_seen, 0);
    }
    const legacy = await client.execute("SELECT id,code_hash FROM laptop_access_code");
    assert.equal(legacy.rows[0].code_hash, snapshot.laptop_access_code[0].code_hash);
    assert.notEqual(invoke().status, 0);
  } finally { client.close(); }
});
