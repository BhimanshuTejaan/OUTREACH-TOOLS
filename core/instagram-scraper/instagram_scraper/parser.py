"""Normalize observed public web-profile structures, retaining unknowns as null."""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone

from .models import Content, MediaChild, Profile
from .text_tags import hashtags, mentions


def nested(data: dict, *keys):
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def count(data: dict, *keys):
    value = nested(data, *keys)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def text(value):
    return value if isinstance(value, str) else None


def profile_from_web(data: dict, username: str) -> tuple[Profile, list[dict]]:
    user = nested(data, "data", "user")
    if not isinstance(user, dict):
        raise ValueError("Profile response has no data.user")
    links = user.get("bio_links") or []
    profile = Profile(
        username=text(user.get("username")) or username,
        profile_url=f"https://www.instagram.com/{username}/",
        full_name=text(user.get("full_name")),
        instagram_id=str(user["id"]) if user.get("id") is not None else None,
        facebook_id=text(user.get("fbid")),
        biography=text(user.get("biography")),
        external_url=text(user.get("external_url")),
        external_links=[x["url"] for x in links if isinstance(x, dict) and isinstance(x.get("url"), str)],
        profile_picture_url=text(user.get("profile_pic_url")),
        hd_profile_picture_url=text(user.get("profile_pic_url_hd")),
        followers_count=count(user, "edge_followed_by", "count"),
        following_count=count(user, "edge_follow", "count"),
        posts_count=count(user, "edge_owner_to_timeline_media", "count"),
        verified=user.get("is_verified") if isinstance(user.get("is_verified"), bool) else None,
        private=user.get("is_private") if isinstance(user.get("is_private"), bool) else None,
        business=user.get("is_business_account") if isinstance(user.get("is_business_account"), bool) else None,
        category=text(user.get("category_name")),
        business_category_name=text(user.get("business_category_name")),
        highlight_count=count(user, "highlight_reel_count"),
    )
    edges = nested(user, "edge_owner_to_timeline_media", "edges") or []
    return profile, [edge["node"] for edge in edges if isinstance(edge, dict) and isinstance(edge.get("node"), dict)]


def profile_from_html(source: str, username: str) -> Profile:
    """Use only literal metadata. Rounded social counts are deliberately omitted."""
    def meta(name: str) -> str | None:
        for tag in re.findall(r"<meta\b[^>]*>", source, flags=re.I):
            if re.search(r'(?:property|name)=["\']' + re.escape(name) + r'["\']', tag, re.I):
                match = re.search(r'content=["\'](.*?)["\']', tag, re.I)
                if match:
                    return html.unescape(match.group(1))
        return None

    title = meta("og:title") or ""
    desc = meta("description") or ""
    name = title.split(" (@", 1)[0].strip() if " (@" in title else None
    bio = desc.split('Instagram: "', 1)[1].rsplit('"', 1)[0] if 'Instagram: "' in desc else None
    if not any((name, bio, meta("og:image"))):
        raise ValueError("Public page contains no usable profile metadata")
    return Profile(username=username, profile_url=f"https://www.instagram.com/{username}/",
                   full_name=name, biography=bio, profile_picture_url=meta("og:image"))


def _caption(node: dict) -> str | None:
    edges = nested(node, "edge_media_to_caption", "edges") or []
    return text(nested(edges[0], "node", "text")) if edges else text(node.get("caption"))


def content_from_node(node: dict, owner: Profile) -> Content:
    shortcode = text(node.get("shortcode"))
    kind = node.get("__typename")
    product = node.get("product_type")
    media_type = "REEL" if product in ("clips", "CLIPS") else {"GraphImage": "IMAGE", "GraphVideo": "VIDEO", "GraphSidecar": "CAROUSEL"}.get(kind, "UNKNOWN")
    if media_type == "VIDEO" and node.get("is_reel") is True:
        media_type = "REEL"
    caption = _caption(node)
    stamp = count(node, "taken_at_timestamp")
    published = datetime.fromtimestamp(stamp, timezone.utc).isoformat() if stamp is not None else None
    location = node.get("location") or {}
    owner_node = node.get("owner") or {}
    dimensions = node.get("dimensions") or {}
    item = Content(
        id=str(node["id"]) if node.get("id") is not None else None,
        shortcode=shortcode,
        url=f"https://www.instagram.com/{'reel' if media_type == 'REEL' else 'p'}/{shortcode}/" if shortcode else None,
        owner_id=str(owner_node.get("id")) if owner_node.get("id") is not None else owner.instagram_id,
        owner_username=text(owner_node.get("username")) or owner.username,
        owner_full_name=owner.full_name,
        type=media_type,
        caption=caption,
        hashtags=hashtags(caption),
        mentions=mentions(caption),
        alt_text=text(node.get("accessibility_caption")),
        location_name=text(location.get("name")),
        location_id=str(location["id"]) if location.get("id") is not None else None,
        timestamp=stamp,
        published_at=published,
        likes=count(node, "edge_media_preview_like", "count"),
        comments=count(node, "edge_media_to_comment", "count") if nested(node, "edge_media_to_comment", "count") is not None else count(node, "edge_media_to_parent_comment", "count"),
        views=count(node, "video_view_count"),
        plays=count(node, "video_play_count"),
        display_url=text(node.get("display_url")),
        video_url=text(node.get("video_url")),
        width=count(dimensions, "width"),
        height=count(dimensions, "height"),
        duration_seconds=node.get("video_duration") if isinstance(node.get("video_duration"), (int, float)) else None,
        pinned=node.get("is_pinned") if isinstance(node.get("is_pinned"), bool) else None,
        comments_disabled=node.get("comments_disabled") if isinstance(node.get("comments_disabled"), bool) else None,
        product_type=text(product),
        source_labels=["profile_timeline"],
    )
    for edge in nested(node, "edge_sidecar_to_children", "edges") or []:
        child = edge.get("node") or {}
        dims = child.get("dimensions") or {}
        item.carousel.append(MediaChild(
            id=str(child["id"]) if child.get("id") is not None else None,
            type={"GraphImage": "IMAGE", "GraphVideo": "VIDEO"}.get(child.get("__typename"), "UNKNOWN"),
            display_url=text(child.get("display_url")), video_url=text(child.get("video_url")),
            width=count(dims, "width"), height=count(dims, "height"),
            duration_seconds=child.get("video_duration") if isinstance(child.get("video_duration"), (int, float)) else None,
            alt_text=text(child.get("accessibility_caption")),
        ))
    item.metric_availability = {metric: getattr(item, metric) is not None for metric in ("views", "plays", "likes", "comments", "shares", "saves")}
    return item
