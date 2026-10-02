"""Parser for structured data observed in anonymous Chromium page HTML."""
from __future__ import annotations

import json
import re
from decimal import Decimal
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlparse

from .models import Content, Highlight, MediaChild, Profile
from .text_tags import hashtags, mentions


class _Scripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[str] = []
        self.current: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type") == "application/json":
            self.current = ""

    def handle_data(self, data):
        if self.current is not None:
            self.current += data

    def handle_endtag(self, tag):
        if tag == "script" and self.current is not None:
            self.scripts.append(self.current)
            self.current = None


def embedded_objects(source: str):
    scripts = _Scripts()
    scripts.feed(source)
    for raw in scripts.scripts:
        try:
            root = json.loads(raw)
        except ValueError:
            continue
        stack = [root]
        while stack:
            value = stack.pop()
            if isinstance(value, dict):
                yield value
                stack.extend(x for x in value.values() if isinstance(x, (dict, list)))
            elif isinstance(value, list):
                stack.extend(x for x in value if isinstance(x, (dict, list)))


def observed_profile_shape(source: str) -> dict:
    """Field names only, for debug evidence without captions or URLs."""
    users = [obj["xig_user_by_username"] for obj in embedded_objects(source)
             if isinstance(obj.get("xig_user_by_username"), dict)]
    profile = max(users, key=lambda value: len(value), default={})
    grid = next((value.get("polaris_ordered_timeline_connection") for value in users
                 if isinstance(value.get("polaris_ordered_timeline_connection"), dict)), {})
    highlights = next((value.get("lox_highlights_connection") for value in users
                       if isinstance(value.get("lox_highlights_connection"), dict)), {})
    grid_edges = grid.get("edges") or []
    highlight_edges = highlights.get("edges") or []
    return {"profile_keys": sorted(profile), "grid_connection_keys": sorted(grid),
            "grid_item_keys": sorted((grid_edges[0].get("node") or {})) if grid_edges else [],
            "highlight_connection_keys": sorted(highlights),
            "highlight_item_keys": sorted((highlight_edges[0].get("node") or {})) if highlight_edges else []}


def meta_content(source: str, name: str) -> str | None:
    for tag in re.findall(r"<meta\b[^>]*>", source, re.I):
        if re.search(r'(?:name|property)=["\']' + re.escape(name) + r'["\']', tag, re.I):
            match = re.search(r'content=["\'](.*?)["\']', tag, re.I | re.S)
            if match:
                return unescape(match.group(1))
    return None


def parse_count(label: str | None) -> int | None:
    if not label:
        return None
    match = re.fullmatch(r"\s*(\d[\d,]*(?:\.\d+)?)\s*([KMB]?)\s*", label, re.I)
    if not match:
        return None
    number = float(match.group(1).replace(",", ""))
    return round(number * {"": 1, "K": 1000, "M": 1000000, "B": 1000000000}[match.group(2).upper()])


def _count_from_meta(source: str, label: str) -> tuple[int | None, str | None]:
    description = meta_content(source, "og:description") or ""
    match = re.search(r"([\d,.]+\s*[KMB]?)\s+" + re.escape(label) + r"\b", description, re.I)
    raw = match.group(1).strip() if match else None
    return parse_count(raw), raw


def profile_from_browser(source: str, visible_text: str, username: str) -> tuple[Profile, list[dict]]:
    profile = Profile(username=username, profile_url=f"https://www.instagram.com/{username}/")
    title = meta_content(source, "og:title") or ""
    if " (@" in title:
        profile.full_name = title.split(" (@", 1)[0].strip()
    profile.profile_picture_url = meta_content(source, "og:image")
    description = meta_content(source, "description") or ""
    if ' on Instagram: "' in description:
        profile.biography = description.split(' on Instagram: "', 1)[1].rsplit('"', 1)[0]
    for field, label in (("followers_count", "Followers"), ("following_count", "Following"), ("posts_count", "Posts")):
        value, raw = _count_from_meta(source, label)
        if value is not None:
            setattr(profile, field, value)
            profile.raw_count_labels[field] = raw
    # The visible counter is fresher than the SEO description when both exist.
    for field, label in (("followers_count", "followers"), ("following_count", "following"), ("posts_count", "posts")):
        match = re.search(r"(?im)^\s*([\d,.]+\s*[KMB]?)\s+" + label + r"\s*$", visible_text)
        if match:
            raw = match.group(1).strip()
            value = parse_count(raw)
            if value is not None:
                setattr(profile, field, value)
                profile.raw_count_labels[field] = raw

    grid_nodes: list[dict] = []
    for obj in embedded_objects(source):
        user = obj.get("xig_user_by_username")
        if not isinstance(user, dict):
            continue
        if user.get("username", username).lower() != username.lower():
            continue
        for field, key in (("full_name", "full_name"), ("biography", "biography"),
                           ("category", "category_name"),
                           ("business_category_name", "business_category_name"),
                           ("profile_picture_url", "profile_pic_url")):
            if isinstance(user.get(key), str) and user[key]:
                setattr(profile, field, user[key])
        for field, key in (("followers_count", "follower_count"), ("following_count", "following_count"),
                           ("posts_count", "all_media_count")):
            if isinstance(user.get(key), int) and not isinstance(user[key], bool):
                setattr(profile, field, user[key])
                profile.raw_count_labels[field] = str(user[key])
        if user.get("pk") is not None:
            profile.instagram_id = str(user["pk"])
        if isinstance(user.get("highlight_reel_count"), int) and not isinstance(user["highlight_reel_count"], bool):
            profile.highlight_count = user["highlight_reel_count"]
        for field, key in (("verified", "is_verified"), ("private", "is_private"),
                           ("business", "is_business_account")):
            if isinstance(user.get(key), bool):
                setattr(profile, field, user[key])
        profile.external_links = [x["url"] for x in user.get("bio_links") or []
                                  if isinstance(x, dict) and isinstance(x.get("url"), str)]
        if profile.external_links:
            profile.external_url = profile.external_links[0]
        connection = user.get("polaris_ordered_timeline_connection") or {}
        edges = connection.get("edges") or []
        if len(edges) > len(grid_nodes):
            grid_nodes = [edge["node"] for edge in edges if isinstance(edge, dict) and isinstance(edge.get("node"), dict)]
    profile.source_labels = ["browser_rendered_html", "browser_embedded_json"]
    if not any((profile.full_name, profile.biography, profile.followers_count is not None, grid_nodes)):
        raise ValueError("Browser page contains no usable profile metadata")
    return profile, grid_nodes


def highlights_from_browser(source: str, owner: Profile) -> list[Highlight]:
    """Collect structured Highlights and distinguish a full list from a page."""
    best: list[dict] = []
    seen_connection = False
    has_next: bool | None = None
    for obj in embedded_objects(source):
        user = obj.get("xig_user_by_username")
        if not isinstance(user, dict):
            continue
        connection = user.get("lox_highlights_connection")
        if not isinstance(connection, dict):
            continue
        edges = connection.get("edges") or []
        if not isinstance(edges, list):
            continue
        page_info = connection.get("page_info") or {}
        next_value = page_info.get("has_next_page")
        if (not seen_connection or len(edges) > len(best)
                or (len(edges) == len(best) and next_value is False)):
            best = edges
            has_next = next_value if isinstance(next_value, bool) else None
            seen_connection = True
    result = []
    seen_ids = set()
    for position, edge in enumerate(best):
        node = edge.get("node") if isinstance(edge, dict) else None
        if not isinstance(node, dict):
            continue
        identifier = str(node["id"]) if node.get("id") is not None else None
        if identifier is not None and identifier in seen_ids:
            continue
        if identifier is not None:
            seen_ids.add(identifier)
        result.append(Highlight(id=str(node["id"]) if node.get("id") is not None else None,
                                title=node.get("title") if isinstance(node.get("title"), str) else None,
                                cover_url=node.get("cover_media_cropped_thumbnail_url"),
                                order=len(result), owner_id=owner.instagram_id))
    if seen_connection:
        owner.highlight_visible_count = len(result)
        owner.highlight_list_complete = has_next is False
        owner.highlight_collection_status = "complete" if has_next is False else "partial"
        if has_next is False:
            owner.highlight_count = len(result)
    else:
        owner.highlight_collection_status = "unavailable"
    return result


def discover_links(hrefs: list[str], username: str) -> list[str]:
    found, seen = [], set()
    for href in hrefs:
        parsed = urlparse(href)
        if parsed.hostname not in {"instagram.com", "www.instagram.com"}:
            continue
        match = re.fullmatch(r"/(?:" + re.escape(username) + r"/)?(p|reel)/([A-Za-z0-9_-]+)/?", parsed.path, re.I)
        if not match:
            continue
        kind, code = match.groups()
        if code not in seen:
            seen.add(code)
            found.append(f"https://www.instagram.com/{username}/{kind.lower()}/{code}/")
    return found


def detailed_node(source: str, shortcode: str) -> dict | None:
    for obj in embedded_objects(source):
        wrapper = obj.get("xig_polaris_media")
        if not isinstance(wrapper, dict) or wrapper.get("code") != shortcode:
            continue
        node = wrapper.get("if_not_gated_logged_out")
        if isinstance(node, dict) and node.get("code") == shortcode:
            return node
    return None


def _number(node: dict, *keys: str) -> int | None:
    for key in keys:
        value = node.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def _dash_duration(manifest: str | None) -> float | None:
    if not manifest:
        return None
    match = re.search(r'\bmediaPresentationDuration="PT(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?"', manifest)
    if not match:
        return None
    hours, minutes, seconds = (Decimal(value) if value else Decimal(0) for value in match.groups())
    return float(hours * 3600 + minutes * 60 + seconds)


def content_from_browser_node(node: dict, owner: Profile, source_label: str) -> Content:
    code = node.get("code")
    caption_data = node.get("caption")
    caption = caption_data.get("text") if isinstance(caption_data, dict) else caption_data if isinstance(caption_data, str) else None
    product = node.get("product_type")
    media_type = "REEL" if product == "clips" else {1: "IMAGE", 2: "VIDEO", 8: "CAROUSEL"}.get(node.get("media_type"), "UNKNOWN")
    stamp = node.get("taken_at") if isinstance(node.get("taken_at"), int) else None
    date_match = re.search(r"\bon\s+((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4})\b", node.get("accessibility_caption") or "", re.I)
    visible_date = datetime.strptime(date_match.group(1), "%B %d, %Y").date().isoformat() if date_match else None
    versions = node.get("video_versions") or []
    image_versions = (node.get("image_versions2") or {}).get("candidates") or []
    user = node.get("user") or {}
    location = node.get("location") or {}
    tag_data = node.get("usertags")
    tags = (tag_data.get("in") or []) if isinstance(tag_data, dict) else []
    item = Content(
        id=str(node["pk"]) if node.get("pk") is not None else None,
        shortcode=code if isinstance(code, str) else None,
        url=node.get("seo_canonical_url") or (f"https://www.instagram.com/{owner.username}/{ 'reel' if media_type == 'REEL' else 'p'}/{code}/" if code else None),
        owner_id=str(user.get("pk")) if user.get("pk") is not None else owner.instagram_id,
        owner_username=user.get("username") or owner.username, owner_full_name=owner.full_name,
        type=media_type, caption=caption,
        hashtags=hashtags(caption),
        mentions=mentions(caption),
        collaborators=[x["username"] for x in node.get("coauthor_producers") or [] if isinstance(x, dict) and isinstance(x.get("username"), str)],
        tagged_users=[tag["user"]["username"] for tag in tags if isinstance(tag, dict)
                      and isinstance(tag.get("user"), dict) and isinstance(tag["user"].get("username"), str)],
        alt_text=node.get("accessibility_caption"),
        location_name=location.get("name"), location_id=str(location["pk"]) if location.get("pk") is not None else None,
        timestamp=stamp, published_at=datetime.fromtimestamp(stamp, timezone.utc).isoformat() if stamp is not None else visible_date,
        date_precision="second" if stamp is not None else "day" if visible_date else None,
        likes=_number(node, "like_count"),
        comments=_number(node, "comment_count"),
        views=_number(node, "video_view_count", "view_count"),
        plays=_number(node, "video_play_count", "play_count"),
        display_url=node.get("display_uri") or (image_versions[0].get("url") if image_versions else None),
        video_url=versions[0].get("url") if versions else None,
        original_width=node.get("original_width") if isinstance(node.get("original_width"), int) else None,
        original_height=node.get("original_height") if isinstance(node.get("original_height"), int) else None,
        duration_seconds=(node.get("video_duration") if isinstance(node.get("video_duration"), (int, float))
                          and not isinstance(node.get("video_duration"), bool) else _dash_duration(node.get("video_dash_manifest"))),
        comments_disabled=node.get("commenting_disabled_for_viewer") if isinstance(node.get("commenting_disabled_for_viewer"), bool) else None,
        pinned=node.get("is_pinned") if isinstance(node.get("is_pinned"), bool) else None,
        product_type=product, source_labels=[source_label],
    )
    for child in node.get("carousel_media") or []:
        pictures = (child.get("image_versions2") or {}).get("candidates") or []
        videos = child.get("video_versions") or []
        item.carousel.append(MediaChild(id=str(child["pk"]) if child.get("pk") is not None else None,
                                        type={1: "IMAGE", 2: "VIDEO"}.get(child.get("media_type"), "UNKNOWN"),
                                        display_url=child.get("display_uri") or (pictures[0].get("url") if pictures else None),
                                        video_url=videos[0].get("url") if videos else None,
                                        original_width=child.get("original_width"), original_height=child.get("original_height"),
                                        alt_text=child.get("accessibility_caption")))
    item.metric_availability = {name: getattr(item, name) is not None for name in ("views", "plays", "likes", "comments", "shares", "saves")}
    return item
