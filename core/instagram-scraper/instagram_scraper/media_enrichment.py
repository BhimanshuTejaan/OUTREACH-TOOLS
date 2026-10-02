"""Bounded HTTP enrichment using Instagram's observed public media document."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from threading import Event, Lock, local
import time
from urllib.parse import urlsplit

import requests

from .browser_parser import content_from_browser_node, detailed_node
from .models import Content, Profile


DOCUMENT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}


@dataclass
class EnrichmentResult:
    posts: list[Content] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    requests: int = 0
    reels_enriched: int = 0
    rate_limited: bool = False
    sample_node_keys: list[str] = field(default_factory=list)
    reel_enrichment_ms: int = 0


def enrich_content_http(items: list[Content], owner: Profile, *, workers: int = 3,
                        timeout: float = 8) -> EnrichmentResult:
    """Fetch each unique media document once; stop queued work after a rate limit."""
    result = EnrichmentResult()
    stop = Event()
    local_session = local()
    sessions: list[requests.Session] = []
    sessions_lock = Lock()
    def needs_detail(item: Content) -> bool:
        if item.caption is None or item.likes is None or item.comments is None:
            return True
        return item.type in ("REEL", "VIDEO") and any(
            value is None for value in (item.views, item.plays, item.duration_seconds))

    targets = list({item.shortcode: item for item in items
                    if item.shortcode and item.url and needs_detail(item)}.values())

    def fetch(item: Content):
        if stop.is_set():
            return item, None, None, 0, []
        parsed = urlsplit(item.url or "")
        if parsed.hostname not in ("instagram.com", "www.instagram.com"):
            return item, None, "invalid media URL", 0, []
        session = getattr(local_session, "value", None)
        if session is None:
            session = requests.Session()
            session.headers.update(DOCUMENT_HEADERS)
            local_session.value = session
            with sessions_lock:
                sessions.append(session)
        attempts = 0
        try:
            for attempt in range(2):
                if stop.is_set():
                    break
                if attempt:
                    time.sleep(0.2)
                attempts += 1
                response = session.get(item.url, timeout=timeout)
                if response.status_code in (403, 429):
                    stop.set()
                    return item, None, f"HTTP {response.status_code}; remaining media requests stopped", attempts, []
                if response.status_code >= 400:
                    return item, None, f"HTTP {response.status_code}", attempts, []
                node = detailed_node(response.text, item.shortcode)
                if node is not None:
                    detail = content_from_browser_node(node, owner, "http_media_document")
                    detail.grid_position = item.grid_position
                    return item, detail, None, attempts, sorted(node)
            return item, None, "media document contained no matching detail node", attempts, []
        except requests.RequestException as exc:
            return item, None, type(exc).__name__, attempts, []
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
            return item, None, f"malformed media details ({type(exc).__name__})", attempts, []

    try:
        with ThreadPoolExecutor(max_workers=max(1, min(workers, 4))) as executor:
            def timed_fetch(item: Content):
                start = time.perf_counter()
                return fetch(item), round((time.perf_counter() - start) * 1000)

            futures = [executor.submit(timed_fetch, item) for item in targets]
            for future in as_completed(futures):
                (item, detail, error, requests_made, node_keys), elapsed_ms = future.result()
                result.requests += requests_made
                if item.type == "REEL":
                    result.reel_enrichment_ms = max(result.reel_enrichment_ms, elapsed_ms)
                if detail is not None:
                    result.posts.append(detail)
                    result.reels_enriched += int(item.type == "REEL")
                    if not result.sample_node_keys:
                        result.sample_node_keys = node_keys
                if error:
                    result.errors.append(f"{item.shortcode}: {error}")
        result.rate_limited = stop.is_set()
    finally:
        for session in sessions:
            session.close()
    return result
