export type ScanResult = {
  username: string;
  report: string;
  profile: Record<string, unknown>;
  posts: Array<Record<string, unknown>>;
  highlights?: Array<Record<string, unknown>>;
  analytics: Record<string, unknown>;
  scan_metadata: Record<string, unknown>;
  target_media?: Record<string, unknown>;
  owner_resolution_ms?: number;
};

async function readJson(response: Response) {
  try { return await response.json() as Record<string, unknown>; }
  catch { throw new Error("The website returned an unreadable response. Please try again."); }
}

export async function requestScan(kind: "profile" | "outreach", value: string, accessCode: string,
  onStatus: (message: string) => void): Promise<ScanResult> {
  onStatus("Sending request to your laptop…");
  const started = await fetch("/api/scan", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ kind, value, accessCode }) });
  const first = await readJson(started);
  if (!started.ok) throw new Error(String(first.error || "Could not start the scan."));
  const job = String(first.job || "");
  const deadline = Date.now() + 180_000;
  while (Date.now() < deadline) {
    await new Promise(resolve => setTimeout(resolve, 1000));
    const response = await fetch("/api/scan?job=" + encodeURIComponent(job), { cache: "no-store" });
    const body = await readJson(response);
    if (!response.ok) throw new Error(String(body.error || "The Instagram scan failed."));
    if (body.result && typeof body.result === "object") return body.result as ScanResult;
    onStatus(body.status === "processing" ? "Your laptop is scanning Instagram…" : "Waiting for your laptop… Keep Reel Transcriber open.");
  }
  throw new Error("Your laptop did not finish the scan in time. Check that Reel Transcriber is open and connected.");
}

export async function requestTranscription(url: string, mode: string, accessCode: string,
  onStatus: (message: string) => void): Promise<string> {
  onStatus("Starting transcription…");
  const started = await fetch("/api/transcribe", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url, mode, accessCode }) });
  const first = await readJson(started);
  if (!started.ok) throw new Error(String(first.error || "Could not start transcription."));
  const job = String(first.job || "");
  const deadline = Date.now() + 2_700_000;
  while (Date.now() < deadline) {
    await new Promise(resolve => setTimeout(resolve, 1000));
    const response = await fetch("/api/transcribe?job=" + encodeURIComponent(job), { cache: "no-store" });
    const body = await readJson(response);
    if (!response.ok) throw new Error(String(body.error || "Transcription failed."));
    if (typeof body.text === "string" && body.text.trim()) return body.text.trim();
    onStatus(mode === "local" ? body.status === "processing" ? "Your laptop is transcribing…" :
      "Waiting for your laptop… Keep Reel Transcriber open." : "Apify is transcribing…");
  }
  throw new Error("Transcription took too long. Please try again.");
}

export function validateMediaUrl(value: string): string | null {
  try {
    const url = new URL(value.trim());
    const match = /^\/(reel|reels|p)\/([A-Za-z0-9_-]+)\/?$/i.exec(url.pathname);
    if (url.protocol !== "https:" || !["instagram.com", "www.instagram.com", "m.instagram.com"].includes(url.hostname)
      || url.port || url.username || url.password || !match) return null;
    return `https://www.instagram.com/${match[1].toLowerCase() === "p" ? "p" : "reel"}/${match[2]}/`;
  } catch { return null; }
}
