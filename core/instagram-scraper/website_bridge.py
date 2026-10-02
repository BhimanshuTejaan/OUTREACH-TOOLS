"""Small adapter used by the existing laptop website worker.

The desktop app and CLI continue to call the same scanner engine directly.
"""
from __future__ import annotations

from pathlib import Path
import re
import os
import tempfile
import time
from urllib.parse import urlsplit

import requests

from instagram_scraper.browser_parser import content_from_browser_node, detailed_node
from instagram_scraper.config import for_mode
from instagram_scraper.engine import scan_profile
from instagram_scraper.export import render_report
from instagram_scraper.media_enrichment import DOCUMENT_HEADERS
from instagram_scraper.models import Profile
from instagram_scraper.username import normalize_username


ROOT = Path(os.environ["OUTREACH_DATA_DIR"])
MEDIA_PATH = re.compile(r"^/(reel|reels|p)/([A-Za-z0-9_-]+)/?$", re.I)


def normalize_media_url(value: str) -> tuple[str, str]:
    try:
        parsed = urlsplit(value.strip())
    except ValueError as exc:
        raise ValueError("Paste a valid Instagram Reel or post URL.") from exc
    match = MEDIA_PATH.fullmatch(parsed.path)
    if (parsed.scheme != "https" or parsed.hostname not in
            ("instagram.com", "www.instagram.com", "m.instagram.com")
            or parsed.port or parsed.username or parsed.password or not match):
        raise ValueError("Paste a public Instagram Reel or post URL, not a profile URL.")
    kind = "reel" if match.group(1).lower() in ("reel", "reels") else "p"
    return f"https://www.instagram.com/{kind}/{match.group(2)}/", match.group(2)


def resolve_instagram_owner(media_url: str) -> dict:
    """Read the media document once and reuse its structured metadata."""
    canonical_url, shortcode = normalize_media_url(media_url)
    started = time.perf_counter()
    response = requests.get(canonical_url, headers=DOCUMENT_HEADERS, timeout=12)
    if response.status_code in (403, 429):
        raise RuntimeError("Instagram limited this request. Please try again later.")
    if response.status_code >= 400:
        raise RuntimeError("This Instagram post is unavailable or private.")
    node = detailed_node(response.text, shortcode)
    if node is None or not isinstance(node.get("user"), dict):
        raise RuntimeError("Could not identify the account that owns this post.")
    username = normalize_username(str(node["user"].get("username") or ""))
    owner = Profile(username=username, profile_url=f"https://www.instagram.com/{username}/")
    media = content_from_browser_node(node, owner, "http_media_document")
    data = media.__dict__.copy()
    data["url"] = canonical_url
    data.pop("video_url", None)
    data.pop("audio_url", None)
    data.pop("display_url", None)
    data.pop("image_urls", None)
    data.pop("carousel", None)
    return {"username": username, "target_media": data,
            "owner_resolution_ms": round((time.perf_counter() - started) * 1000)}


def scan_light(value: str) -> dict:
    username = normalize_username(value)
    with tempfile.TemporaryDirectory(prefix="scan-", dir=ROOT / "tmp") as output:
        result, _folder = scan_profile(username, for_mode("light"), Path(output), value)
    data = result.to_dict()
    return {"username": username, "report": render_report(result),
            "profile": data["profile"], "posts": data["posts"],
            "highlights": data["highlights"],
            "analytics": result.analytics, "scan_metadata": result.scan_metadata}


def run_website_job(kind: str, value: str) -> dict:
    if kind == "profile":
        return scan_light(value)
    if kind == "outreach":
        owner = resolve_instagram_owner(value)
        result = scan_light(owner["username"])
        result["target_media"] = owner["target_media"]
        result["owner_resolution_ms"] = owner["owner_resolution_ms"]
        return result
    raise ValueError("Unknown scan request.")
