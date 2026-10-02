from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from .analytics import partition_posts, preview
from .models import Scan


def compact(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"
    return str(value).replace("\n", " ")


def short_number(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        absolute = abs(value)
        if absolute >= 1_000_000:
            return f"{value / 1_000_000:.2f}M"
        if absolute >= 1_000:
            return f"{value / 1_000:.1f}K"
        if isinstance(value, float):
            return f"{value:.1f}".rstrip("0").rstrip(".")
        return str(value)
    return compact(value)


def link_label(url: str) -> str:
    parsed = urlsplit(url if "://" in url else "https://" + url)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if not host:
        return url
    if host in ("youtube.com", "youtu.be", "m.youtube.com"):
        return "YouTube"
    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        return "TikTok"
    if host == "calendly.com" or host.endswith(".calendly.com"):
        return "Calendly"
    return host


def _content_line(item, prefix: str, show_likes: bool, show_comments: bool,
                  show_views: bool, show_plays: bool, caption_limit: int = 120) -> str:
    parts = [prefix]
    if item.published_at:
        parts.append(item.published_at[:10])
    parts.append(item.type)
    metrics = []
    if show_views and item.views is not None:
        metrics.append(f"V={short_number(item.views)}")
    if show_plays and item.plays is not None:
        metrics.append(f"P={short_number(item.plays)}")
    if show_likes and item.likes is not None:
        metrics.append(f"L={short_number(item.likes)}")
    if show_comments and item.comments is not None:
        metrics.append(f"C={short_number(item.comments)}")
    if metrics:
        parts.append(" ".join(metrics))
    if item.type in ("REEL", "VIDEO") and item.duration_seconds is not None:
        parts.append(f"{round(item.duration_seconds)}s")
    caption = preview(item.caption, caption_limit)
    if caption:
        parts.append(json.dumps(caption, ensure_ascii=False))
    return " | ".join(parts)


def render_report(scan: Scan) -> str:
    p, a, m = scan.profile, scan.analytics, scan.scan_metadata
    pinned, recent = partition_posts(scan.posts)
    identity = " | ".join(str(value) for value in (f"@{p.username}", p.full_name) if value)
    counts = [(name, value) for name, value in (("followers", p.followers_count),
                                                ("following", p.following_count),
                                                ("posts", p.posts_count), ("verified", p.verified)) if value is not None]
    lines = ["ACCOUNT", identity]
    if counts:
        lines.append(" ".join(f"{name}={compact(value) if isinstance(value, bool) else short_number(value)}"
                              for name, value in counts))
    visible_highlights = len(scan.highlights)
    exact_highlights = p.highlight_count if p.highlight_count is not None and p.highlight_count >= visible_highlights else None
    if exact_highlights is None and p.highlight_list_complete is True:
        exact_highlights = visible_highlights
    details = [(name, value) for name, value in (("business", p.business),
                                                 ("category", p.category or p.business_category_name))
               if value is not None]
    if exact_highlights is not None:
        details.append(("highlights", exact_highlights))
    elif visible_highlights:
        details.append(("highlights>=", visible_highlights))
    if details:
        lines.append(" ".join(f"{name}{'' if name.endswith('=') else '='}{compact(value)}" for name, value in details))
    if p.biography:
        lines.append(f"bio={json.dumps(preview(p.biography, 220), ensure_ascii=False)}")
    urls = list(dict.fromkeys(p.external_links or ([p.external_url] if p.external_url else [])))
    if urls:
        lines.append("links=" + " | ".join(dict.fromkeys(link_label(url) for url in urls)))
    if scan.highlights:
        titles = [item.title for item in scan.highlights if item.title]
        if titles:
            shown = min(5, len(titles))
            extra = (exact_highlights - shown) if exact_highlights is not None else (visible_highlights - shown)
            suffix = f" | +{extra} {'more' if exact_highlights is not None else 'collected'}" if extra > 0 else ""
            lines.append("highlight_titles=" + " | ".join(titles[:shown]) + suffix)
    lines.extend(["", "SCAN", f"mode={m['mode']}", f"status={m['status']}"])
    if m["content_collection_status"] != "failed":
        lines.append(f"items={a['items_scanned']}/{m['content_items_requested']}")
    else:
        lines.append("items=unavailable")
    if a["date_range"]["oldest"] and a["date_range"]["newest"]:
        lines.append(f"recent_range={a['date_range']['oldest']}..{a['date_range']['newest']}")
    if a["posts_per_week"] is not None:
        lines.append(f"posts/week={short_number(a['posts_per_week'])}")
    mix = [(name, a[key]) for name, key in (("reels", "reels_count"), ("carousels", "carousels_count"),
                                            ("images", "images_count"), ("videos", "videos_count"))]
    unknown = a["items_scanned"] - sum(value for _, value in mix)
    lines.extend(["", "CONTENT MIX", " ".join(f"{name}={value}" for name, value in mix if value or name != "videos")
                  + (f" unknown={unknown}" if unknown > 0 else ""), "", "PERFORMANCE"])
    lines.append(f"sample={a['recent_items_count']} recent posts")
    confirmed = [item for item in pinned if item.recency_role == "pinned"]
    possible = [item for item in pinned if item.recency_role == "suspected_pinned"]
    if confirmed:
        lines.append(f"pinned_excluded={len(confirmed)}")
    if possible:
        lines.append(f"possible_pins_excluded={len(possible)}")
    unavailable = []
    metric_specs = ([('reel_views', 'reel_views'), ('reel_plays', 'reel_plays')]
                    if a['recent_reels_count'] else []) + [('likes', 'likes'), ('comments', 'comments')]
    for label, key in metric_specs:
        values = a[key]
        if values["available"]:
            total = a['recent_reels_count'] if label.startswith("reel_") else a['recent_items_count']
            coverage = f" available={values['available']}/{total}" if values['available'] < total else ""
            lines.append(f"{label} median={short_number(values['median'])} avg={short_number(values['average'])}{coverage}")
        else:
            unavailable.append(label)
    if unavailable:
        lines.append(f"{'/'.join(unavailable)} unavailable in Light Scan")
    show_views = a["views"]["available"] > 0
    show_plays = a["reel_plays"]["available"] > 0
    show_likes = a["likes"]["available"] > 0
    show_comments = a["comments"]["available"] > 0
    if a["reel_views"]["available"]:
        leaders = sorted((item for item in recent if item.type == "REEL" and item.views is not None),
                         key=lambda item: item.views, reverse=True)[:3]
        heading = "TOP REELS BY VIEWS"
    elif show_likes:
        leaders = sorted((item for item in recent if item.likes is not None),
                         key=lambda item: item.likes, reverse=True)[:3]
        heading = "TOP RECENT BY LIKES"
    else:
        leaders = []
    if leaders:
        lines.extend(["", heading])
        for n, item in enumerate(leaders, 1):
            lines.append(_content_line(item, f"{n:02}", show_likes, show_comments,
                                       show_views, show_plays, 75))
    for heading, items in (("PINNED", confirmed), ("OUT-OF-SEQUENCE / POSSIBLE PIN", possible)):
        if items:
            lines.extend(["", heading])
            for n, item in enumerate(items, 1):
                lines.append(_content_line(item, f"{n:02}", show_likes, show_comments,
                                           show_views, show_plays))
    lines.extend(["", "RECENT"])
    for n, item in enumerate(recent, 1):
        lines.append(_content_line(item, f"{n:02}", show_likes, show_comments,
                                   show_views, show_plays))
    limitations = []
    if m["content_collection_status"] == "failed":
        limitations.append("recent content collection failed")
    elif m["content_collection_status"] == "partial":
        limitations.append("some recent media details unavailable")
    if any(item.collector == "content_metrics" for item in scan.errors):
        limitations.append("some media metrics unavailable")
    if p.category is None and p.business_category_name is None:
        limitations.append("category unavailable")
    if p.business is None:
        limitations.append("business status unavailable")
    if p.highlight_collection_status == "partial" or (visible_highlights and exact_highlights is None):
        limitations.append("Highlight list incomplete; more require login")
    elif p.highlight_collection_status == "unavailable" and exact_highlights is None:
        limitations.append("Highlights unavailable")
    if p.highlight_count is not None and p.highlight_count < visible_highlights:
        limitations.append("Highlight count conflicts with collected list")
    if possible:
        limitations.append("pin state unconfirmed")
    if a["posts_per_week"] is not None and any(item.date_precision == "day" for item in recent):
        limitations.append("posting cadence uses day-level dates")
    if "highlight_contents_not_scanned_in_light" in m["collectors_skipped"]:
        limitations.append("Highlight contents not scanned")
    if limitations:
        lines.extend(["", "LIMITATIONS"])
        lines.extend(dict.fromkeys(limitations))
    return "\n".join(lines) + "\n"


def save(scan: Scan, output_root: Path) -> Path:
    stamp = datetime.fromisoformat(scan.scan_metadata["started_at"]).strftime("%Y-%m-%d_%H%M%S")
    folder = output_root / f"{scan.profile.username}_{stamp}"
    suffix = 2
    while folder.exists():
        folder = output_root / f"{scan.profile.username}_{stamp}_{suffix}"
        suffix += 1
    folder.mkdir(parents=True)
    data = scan.to_dict()
    for filename, value in {
        "raw.json": data, "profile.json": data["profile"], "posts.json": data["posts"],
        "reels.json": data["reels"], "highlights.json": data["highlights"],
        "tagged_posts.json": data["tagged_posts"], "comments.json": [c for p in data["posts"] for c in p["comment_sample"]],
        "scan_metadata.json": data["scan_metadata"],
    }.items():
        (folder / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (folder / "report.txt").write_text(render_report(scan), encoding="utf-8")
    return folder
