import type { ScanResult } from "./browser-jobs";

const str = (value: unknown) => typeof value === "string" ? value.trim() : "";
const number = (value: unknown) => typeof value === "number" && Number.isFinite(value) ? value : null;
const clean = (value: unknown) => str(value).replace(/\s+/g, " ");
function brief(value: unknown, max = 140) {
  const text = clean(value);
  if (text.length <= max) return text;
  return text.slice(0, max).replace(/\s+\S*$/, "").replace(/[ ,.;:]+$/, "") + "…";
}
function compact(value: unknown) {
  const n = number(value);
  if (n === null) return "";
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
  if (Math.abs(n) >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return Number.isInteger(n) ? String(n) : String(Math.round(n * 10) / 10);
}
function linkLabel(value: unknown) {
  try {
    const url = new URL(str(value));
    const host = url.hostname.replace(/^www\./, "");
    if (["youtube.com", "youtu.be"].includes(host)) return "YouTube";
    if (host === "tiktok.com") return "TikTok";
    if (host === "calendly.com") return "Calendly";
    return host;
  } catch { return ""; }
}
function mediaLine(item: Record<string, unknown>, index: number) {
  const parts = [String(index).padStart(2, "0"), str(item.published_at).slice(0, 10), str(item.type)];
  for (const [label, key] of [["V", "views"], ["L", "likes"], ["C", "comments"]]) {
    if (number(item[key]) !== null) parts.push(`${label}=${compact(item[key])}`);
  }
  const caption = brief(item.caption);
  if (caption) parts.push(JSON.stringify(caption));
  return parts.filter(Boolean).join(" | ");
}

export function buildOutreachContext(sourceUrl: string, scan: ScanResult | null, transcript: string | null,
  errors: { scan?: string; transcript?: string } = {}) {
  const p = scan?.profile || {};
  const a = scan?.analytics || {};
  const target = scan?.target_media || {};
  const posts = scan?.posts || [];
  const recent = posts.filter(item => !["pinned", "suspected_pinned"].includes(str(item.recency_role)))
    .sort((left, right) => str(right.published_at).localeCompare(str(left.published_at)));
  const lines = ["OUTREACH CONTEXT", "", "TARGET", scan?.username ? `@${scan.username}` : "account unavailable", `source_video=${sourceUrl}`];
  if (scan) {
    lines.push("", "PROFILE");
    if (str(p.full_name)) lines.push(`name=${clean(p.full_name)}`);
    for (const [label, key] of [["followers", "followers_count"], ["following", "following_count"], ["posts", "posts_count"], ["highlights", "highlight_count"]]) {
      if (number(p[key]) !== null) lines.push(`${label}=${compact(p[key])}`);
    }
    for (const key of ["verified", "business"] as const) if (typeof p[key] === "boolean") lines.push(`${key}=${p[key]}`);
    const category = str(p.category) || str(p.business_category_name);
    if (category) lines.push(`category=${category}`);
    if (str(p.biography)) lines.push(`bio=${JSON.stringify(brief(p.biography, 220))}`);
    const links = Array.isArray(p.external_links) ? p.external_links.map(linkLabel).filter(Boolean) : [];
    if (links.length) lines.push(`links=${[...new Set(links)].join(" | ")}`);
    lines.push("", "CONTENT ACTIVITY");
    if (number(a.posts_per_week) !== null) lines.push(`posts/week=${compact(a.posts_per_week)}`);
    const mix = [["reels", "reels_count"], ["carousels", "carousels_count"], ["images", "images_count"]]
      .map(([label, key]) => `${label}=${number(a[key]) ?? 0}`);
    lines.push(mix.join(" "));
    const metrics: string[] = [];
    for (const [label, key] of [["likes", "likes"], ["comments", "comments"], ["reel_views", "reel_views"]]) {
      const entry = a[key];
      if (entry && typeof entry === "object") {
        const value = (entry as Record<string, unknown>).median;
        if (number(value) !== null) metrics.push(`${label} median=${compact(value)}`);
      }
    }
    if (metrics.length) lines.push("", "PERFORMANCE", ...metrics);
    const leaders = [...recent].filter(item => number(item.views) !== null || number(item.likes) !== null)
      .sort((left, right) => (number(right.views) ?? number(right.likes) ?? 0) - (number(left.views) ?? number(left.likes) ?? 0)).slice(0, 3);
    if (leaders.length) lines.push("", "TOP RECENT CONTENT", ...leaders.map(mediaLine));
    if (recent.length) lines.push("", "RECENT CONTENT", ...recent.slice(0, 5).map(mediaLine));
    lines.push("", "TARGET VIDEO");
    for (const [label, key] of [["date", "published_at"], ["type", "type"]]) {
      const value = str(target[key]);
      if (value) lines.push(`${label}=${label === "date" ? value.slice(0, 10) : value}`);
    }
    for (const key of ["views", "plays", "likes", "comments", "duration_seconds"])
      if (number(target[key]) !== null) lines.push(`${key}=${compact(target[key])}`);
    if (typeof target.pinned === "boolean") lines.push(`pinned=${target.pinned}`);
    if (str(target.caption)) lines.push(`caption=${JSON.stringify(brief(target.caption, 500))}`);
  } else if (errors.scan) lines.push("", "PROFILE SCAN", `unavailable: ${errors.scan}`);
  lines.push("", "TRANSCRIPT");
  lines.push(transcript?.trim() || `unavailable${errors.transcript ? `: ${errors.transcript}` : ""}`);
  lines.push("", "TASK", "Create a personalized 3-paragraph Instagram outreach message.",
    "Use specific evidence from the target video or profile. Be human, casual and respectful.",
    "Avoid generic praise, fake claims, guaranteed results, and template phrasing.",
    "Consider scripting, structure, storytelling, B-roll, positioning, CTA and editing only when supported by the context.",
    "Keep it concise enough for an Instagram DM. Output only the message.");
  return lines.join("\n");
}
