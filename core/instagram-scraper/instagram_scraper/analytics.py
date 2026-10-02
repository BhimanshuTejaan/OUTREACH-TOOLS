from __future__ import annotations

from datetime import date, datetime, timezone
from statistics import mean, median

from .models import Content


def unique_items(items: list[Content]) -> list[Content]:
    seen: set[str] = set()
    result = []
    for item in items:
        key = item.id or item.shortcode or item.url
        if key is None:
            result.append(item)
        elif key not in seen:
            seen.add(key)
            result.append(item)
    return result


def distribution(items: list[Content], field: str) -> dict:
    values = [getattr(item, field) for item in items if getattr(item, field) is not None]
    return {"available": len(values), "total": sum(values) if values else None,
            "average": mean(values) if values else None,
            "median": median(values) if values else None,
            "min": min(values) if values else None,
            "max": max(values) if values else None}


def _content_date(item: Content) -> date | None:
    if item.published_at:
        try:
            return date.fromisoformat(item.published_at[:10])
        except ValueError:
            return None
    if item.timestamp is not None:
        return datetime.fromtimestamp(item.timestamp, timezone.utc).date()
    return None


def partition_posts(items: list[Content]) -> tuple[list[Content], list[Content]]:
    """Keep confirmed or likely pinned grid items out of chronological cadence."""
    items = unique_items(items)
    grid = sorted([item for item in items if item.grid_position is not None], key=lambda x: x.grid_position)
    for position, item in enumerate(grid):
        if item.pinned is True:
            item.recency_role = "pinned"
            item.pin_evidence = "source_is_pinned"
            continue
        item_date = _content_date(item)
        later_dates = [_content_date(other) for other in grid[position + 1:]]
        later_dates = [value for value in later_dates if value is not None]
        newer_later = sum((value - item_date).days >= 14 for value in later_dates) if item_date else 0
        if position < 3 and len(later_dates) >= 2 and newer_later >= min(3, len(later_dates)) and item.pinned is not False:
            item.recency_role = "suspected_pinned"
            item.pin_evidence = "grid_date_inversion"
        else:
            item.recency_role = "recent" if item_date else "unknown_date"
    for item in items:
        if item.grid_position is None:
            item.recency_role = "pinned" if item.pinned is True else "recent" if _content_date(item) else "unknown_date"
            if item.pinned is True:
                item.pin_evidence = "source_is_pinned"
    pinned = [item for item in items if item.recency_role in ("pinned", "suspected_pinned")]
    recent = [item for item in items if item.recency_role not in ("pinned", "suspected_pinned")]
    pinned.sort(key=lambda x: x.grid_position if x.grid_position is not None else 10**9)
    recent.sort(key=lambda x: x.published_at or "", reverse=True)
    return pinned, recent


def summarize(items: list[Content], followers: int | None, now: datetime | None = None) -> dict:
    items = unique_items(items)
    now = now or datetime.now(timezone.utc)
    pinned, recent = partition_posts(items)
    dated = sorted([value for item in recent if (value := _content_date(item)) is not None])
    gaps = [(b - a).days for a, b in zip(dated, dated[1:]) if b >= a]
    span_days = (dated[-1] - dated[0]).days if len(dated) >= 2 else None
    views = distribution(recent, "views")
    reels = [x for x in recent if x.type == "REEL"]
    durations = distribution(reels, "duration_seconds")
    valid_view_ratios = [x.likes / x.views for x in recent if x.likes is not None and x.views is not None and x.views > 0]
    valid_comment_ratios = [x.comments / x.views for x in recent if x.comments is not None and x.views is not None and x.views > 0]
    valid_engagement = [(x.likes + x.comments) / followers for x in recent if followers and x.likes is not None and x.comments is not None]
    valid_follower_views = [x.views / followers for x in recent if followers and x.views is not None]
    result = {
        "items_scanned": len(items), "recent_items_count": len(recent), "pinned_or_out_of_sequence_count": len(pinned),
        "reels_count": sum(x.type == "REEL" for x in items),
        "recent_reels_count": len(reels),
        "images_count": sum(x.type == "IMAGE" for x in items),
        "carousels_count": sum(x.type == "CAROUSEL" for x in items),
        "videos_count": sum(x.type == "VIDEO" for x in items),
        "date_range": {"oldest": dated[0].isoformat() if dated else None,
                       "newest": dated[-1].isoformat() if dated else None},
        "posts_per_week": (len(dated) - 1) * 7 / span_days if span_days and span_days > 0 else None,
        "average_gap_days": mean(gaps) if gaps else None,
        "median_gap_days": median(gaps) if gaps else None,
        "views": views, "likes": distribution(recent, "likes"),
        "comments": distribution(recent, "comments"),
        "reel_views": distribution(reels, "views"),
        "reel_plays": distribution(reels, "plays"),
        "reel_duration_seconds": durations,
        "ratios": {"likes_per_view_median": median(valid_view_ratios) if valid_view_ratios else None,
                   "comments_per_view_median": median(valid_comment_ratios) if valid_comment_ratios else None,
                   "engagement_per_follower_median": median(valid_engagement) if valid_engagement else None,
                   "views_per_follower_median": median(valid_follower_views) if valid_follower_views else None},
    }

    return result


def reference(item: Content, now: datetime, median_views: float | None, followers: int | None) -> dict:
    return {"shortcode": item.shortcode, "url": item.url, "type": item.type,
            "date": item.published_at[:10] if item.published_at else None,
            "age_days": round((now.timestamp() - item.timestamp) / 86400, 1) if item.timestamp else None,
            "views": item.views, "likes": item.likes, "comments": item.comments,
            "duration_seconds": item.duration_seconds, "pinned": item.pinned,
            "caption_preview": preview(item.caption),
            "views_multiple": round(item.views / median_views, 2) if item.views is not None and median_views and median_views > 0 else None,
            "views_per_follower": round(item.views / followers, 4) if item.views is not None and followers and followers > 0 else None,
            "engagement_per_follower": round((item.likes + item.comments) / followers, 4) if item.likes is not None and item.comments is not None and followers and followers > 0 else None}


def preview(value: str | None, limit: int = 150) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"
