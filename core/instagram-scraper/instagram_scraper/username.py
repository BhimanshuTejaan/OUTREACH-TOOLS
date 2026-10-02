import re
from urllib.parse import urlparse


RESERVED = {"p", "reel", "reels", "stories", "explore", "accounts", "direct", "about"}


def normalize_username(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Username or profile URL is required")
    if value.startswith("@"):
        value = value[1:]
    if "/" in value or value.lower().startswith("www."):
        parsed = urlparse(value if "://" in value else "https://" + value)
        if parsed.hostname not in {"instagram.com", "www.instagram.com"}:
            raise ValueError("Only instagram.com profile URLs are accepted")
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) != 1:
            raise ValueError("Expected a profile URL, not a post or subpage")
        value = parts[0]
    value = value.lower()
    if not re.fullmatch(r"[a-z0-9._]{1,30}", value) or value in RESERVED:
        raise ValueError("Invalid Instagram username")
    return value
