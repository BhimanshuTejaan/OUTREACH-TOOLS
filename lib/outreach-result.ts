import type { ScanResult } from "./browser-jobs";
import { buildOutreachContext } from "./outreach-context";

export function assembleOutreachResult(
  mediaUrl: string,
  scan: ScanResult | null,
  transcript: string | null,
  errors: { scan?: string; transcript?: string } = {},
) {
  const profile = scan?.profile ?? null;
  const posts = scan?.posts ?? [];
  const recent = posts.filter(item => item.recency_role !== "pinned" && item.recency_role !== "suspected_pinned")
    .sort((a, b) => String(b.published_at ?? "").localeCompare(String(a.published_at ?? "")));
  const pinned = posts.filter(item => item.recency_role === "pinned" || item.recency_role === "suspected_pinned");
  const analytics = scan?.analytics ?? null;
  const stats = analytics as Record<string, unknown> | null;
  return {
    status: scan && transcript ? "success" : "partial",
    username: scan?.username ?? null,
    source_url: mediaUrl,
    profile,
    followers: profile?.followers_count ?? null,
    following: profile?.following_count ?? null,
    posts_count: profile?.posts_count ?? null,
    bio: profile?.biography ?? null,
    category: profile?.category ?? profile?.business_category_name ?? null,
    business: profile?.business ?? null,
    highlights: {
      count: profile?.highlight_count ?? null,
      visible_count: profile?.highlight_visible_count ?? null,
      collection_status: profile?.highlight_collection_status ?? null,
      items: scan?.highlights ?? [],
    },
    performance: analytics,
    content_mix: stats ? {
      reels: stats.reels_count ?? null,
      carousels: stats.carousels_count ?? null,
      images: stats.images_count ?? null,
      videos: stats.videos_count ?? null,
    } : null,
    recent_content: recent,
    pinned_or_out_of_sequence: pinned,
    target_media: scan?.target_media ?? null,
    transcript,
    context: buildOutreachContext(mediaUrl, scan, transcript, errors),
    scan_status: scan?.scan_metadata?.status ?? null,
    errors: {
      scan: errors.scan || null,
      transcript: errors.transcript || null,
    },
  };
}
