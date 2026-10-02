from __future__ import annotations

from dataclasses import fields
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import json
import time
from playwright.sync_api import Error as PlaywrightError

from .analytics import summarize, unique_items
from .browser_client import collect_light
from .client import PublicClient, SourceError
from .config import Config
from .export import save
from .media_enrichment import enrich_content_http
from .models import Content, Profile, Scan, ScanError
from .parser import content_from_node, profile_from_html, profile_from_web


def _merge_profile(base: Profile, incoming: Profile) -> Profile:
    labels = base.source_labels + incoming.source_labels
    for item in fields(Profile):
        name = item.name
        value = getattr(incoming, name)
        if value is not None and value != [] and value != {}:
            setattr(base, name, value)
    base.source_labels = list(dict.fromkeys(labels))
    return base


def _merge_content(base: Content, incoming: Content) -> Content:
    labels = base.source_labels + incoming.source_labels
    for item in fields(Content):
        name = item.name
        value = getattr(incoming, name)
        if value is not None and value != [] and value != {}:
            setattr(base, name, value)
    base.source_labels = list(dict.fromkeys(labels))
    base.metric_availability = {name: getattr(base, name) is not None for name in ("views", "plays", "likes", "comments", "shares", "saves")}
    return base


def scan_profile(username: str, config: Config, output_root: Path, input_value: str) -> tuple[Scan, Path]:
    started = datetime.now(timezone.utc)
    started_clock = time.perf_counter()
    metadata = {"target_username": username, "input_url": input_value if "instagram.com" in input_value else None,
                "mode": config.mode, "started_at": started.isoformat(), "finished_at": None,
                "duration_seconds": None, "content_items_requested": config.max_posts,
                "content_items_collected": 0, "collectors_attempted": [],
                "collectors_succeeded": [], "collectors_failed": [], "collectors_skipped": [],
                "content_collection_status": "failed", "content_collection_stage": "discovery", "content_links_discovered": None,
                "content_items_detailed": 0, "partial_scan": True, "status": "partial", "coverage": "partial",
                "timing_ms": {}, "request_counts": {"direct_http": 0, "media_http": 0, "browser_network": 0,
                                                       "http_total": 0, "blocked_resources": 0,
                                                       "browser_navigations": 0, "post_detail_requests": 0,
                                                       "reels_enriched": 0}}
    result = Scan(metadata, Profile(username=username, profile_url=f"https://www.instagram.com/{username}/"))
    client = PublicClient(config.timeout_seconds, config.request_delay_seconds, config.retries)
    debug_files: dict[str, bytes | str] = {}

    def error(collector: str, exc: Exception) -> None:
        result.errors.append(ScanError(collector, type(exc).__name__, str(exc), datetime.now(timezone.utc).isoformat()))
        if collector not in metadata["collectors_failed"]:
            metadata["collectors_failed"].append(collector)

    def fetch_structured():
        start = time.perf_counter()
        try:
            return client.profile_json(username), round((time.perf_counter() - start) * 1000), None
        except (SourceError, ValueError) as exc:
            return None, round((time.perf_counter() - start) * 1000), exc

    profile_pool = ThreadPoolExecutor(max_workers=1)
    metadata["collectors_attempted"].append("profile_structured")
    profile_future = profile_pool.submit(fetch_structured)
    try:
        if result.profile.private is not True:
            metadata["collectors_attempted"].append("profile_browser")
            metadata["collectors_attempted"].append("content_browser")
            try:
                browser = collect_light(username, config.max_posts, config.debug_browser, config.debug)
                metadata["timing_ms"].update(browser.timing_ms)
                metadata["request_counts"]["browser_navigations"] = browser.browser_navigations
                metadata["request_counts"]["post_detail_requests"] = browser.post_detail_requests
                metadata["request_counts"]["browser_network"] = browser.browser_network_requests
                metadata["request_counts"]["blocked_resources"] = browser.blocked_resource_requests
                debug_files = browser.debug_files
                metadata["content_links_discovered"] = len(browser.links)
                metadata["content_items_detailed"] = browser.detailed_count
                if browser.profile is not None:
                    result.profile = _merge_profile(result.profile, browser.profile)
                    result.profile.error_state = None
                    result.profile.error_description = None
                    metadata["collectors_succeeded"].append("profile_browser")
                if browser.highlights:
                    result.highlights = browser.highlights
                for collector, message in browser.errors:
                    error(collector, ValueError(message))
                if browser.links:
                    metadata["collectors_succeeded"].append("content_browser")
                by_code = {x.shortcode: x for x in result.posts if x.shortcode}
                for item in browser.posts:
                    if item.shortcode in by_code:
                        by_code[item.shortcode] = _merge_content(by_code[item.shortcode], item)
                    else:
                        by_code[item.shortcode] = item
                result.posts = unique_items(list(by_code.values()))
                if browser.links:
                    order = {url.rstrip("/").split("/")[-1]: i for i, url in enumerate(browser.links)}
                    result.posts.sort(key=lambda x: order.get(x.shortcode, len(order)))
                result.posts = result.posts[:config.max_posts]
                result.reels = [x for x in result.posts if x.type == "REEL"]
                expected = min(result.profile.posts_count, config.max_posts) if result.profile.posts_count is not None else None
                if expected == 0 and not browser.links:
                    metadata["content_collection_status"] = "empty"
                elif browser.links and len(browser.posts) == len(browser.links) and (expected is None or len(browser.links) >= expected):
                    metadata["content_collection_status"] = "complete"
                elif result.posts:
                    metadata["content_collection_status"] = "partial"
            except (RuntimeError, ValueError, SourceError, PlaywrightError) as exc:
                error("content_browser", exc)
                if result.posts:
                    metadata["content_collection_status"] = "partial"

        structured_data, fetch_ms, fetch_error = profile_future.result()
        metadata["timing_ms"]["profile_fetch_ms"] = fetch_ms
        metadata["timing_ms"]["profile_ms"] = max(fetch_ms, metadata["timing_ms"].get("profile_browser_ms", 0))
        if fetch_error is not None:
            error("profile_structured", fetch_error)
            if "profile_browser" not in metadata["collectors_succeeded"]:
                result.profile.error_state = type(fetch_error).__name__
                result.profile.error_description = str(fetch_error)
        else:
            try:
                profile, nodes = profile_from_web(structured_data, username)
                result.profile = _merge_profile(result.profile, profile)
                metadata["collectors_succeeded"].append("profile_structured")
                if profile.private is True:
                    metadata["collectors_skipped"].append("posts_private")
                else:
                    metadata["collectors_attempted"].append("posts")
                    by_code = {item.shortcode: item for item in result.posts if item.shortcode}
                    for node in nodes[:config.max_posts]:
                        try:
                            item = content_from_node(node, profile)
                            if item.shortcode in by_code:
                                _merge_content(by_code[item.shortcode], item)
                            else:
                                by_code[item.shortcode] = item
                        except (ValueError, TypeError, OverflowError) as exc:
                            error("post_item", exc)
                    result.posts = unique_items(list(by_code.values()))[:config.max_posts]
                    result.reels = [x for x in result.posts if x.type == "REEL"]
                    if nodes or profile.posts_count == 0:
                        metadata["collectors_succeeded"].append("posts")
                    if metadata["content_collection_status"] == "failed" and result.posts:
                        metadata["content_collection_status"] = "partial"
            except (SourceError, ValueError) as exc:
                error("profile_structured", exc)

        if "profile_browser" not in metadata["collectors_succeeded"] and "profile_structured" not in metadata["collectors_succeeded"]:
            metadata["collectors_attempted"].append("profile_html")
            try:
                result.profile = _merge_profile(result.profile, profile_from_html(client.profile_html(username), username))
                metadata["collectors_succeeded"].append("profile_html")
            except (SourceError, ValueError) as exc:
                error("profile_html", exc)

        if result.posts and result.profile.private is not True:
            metadata["collectors_attempted"].append("content_metrics")
            metrics_start = time.perf_counter()
            enriched = enrich_content_http(result.posts, result.profile)
            metadata["timing_ms"]["content_metrics_ms"] = round((time.perf_counter() - metrics_start) * 1000)
            metadata["timing_ms"]["reel_enrichment_ms"] = enriched.reel_enrichment_ms
            metadata["request_counts"]["media_http"] = enriched.requests
            metadata["request_counts"]["post_detail_requests"] += enriched.requests
            metadata["request_counts"]["reels_enriched"] = enriched.reels_enriched
            metadata["content_items_detailed"] = len(enriched.posts)
            if config.debug and enriched.sample_node_keys:
                debug_files["media_response_shape.json"] = json.dumps({"media_item_keys": enriched.sample_node_keys}, indent=2)
            by_code = {item.shortcode: item for item in result.posts if item.shortcode}
            for detail in enriched.posts:
                if detail.shortcode in by_code:
                    _merge_content(by_code[detail.shortcode], detail)
            result.reels = [item for item in result.posts if item.type == "REEL"]
            if enriched.posts:
                metadata["collectors_succeeded"].append("content_metrics")
            for message in enriched.errors:
                error("content_metrics", ValueError(message))

        # The profile may expose titles and covers; inner Story content is outside Light.
        metadata["collectors_skipped"].append("highlight_contents_not_scanned_in_light")
    finally:
        profile_pool.shutdown(wait=True)
        client.close()
        metadata["request_counts"]["direct_http"] = client.requests_count
        metadata["request_counts"]["http_total"] = (client.requests_count + metadata["request_counts"]["media_http"]
                                                     + metadata["request_counts"]["browser_network"])
        analytics_start = time.perf_counter()
        result.analytics = summarize(result.posts, result.profile.followers_count)
        metadata["timing_ms"]["analytics_ms"] = round((time.perf_counter() - analytics_start) * 1000)
        metadata["content_items_collected"] = len(result.posts)
        metadata["finished_at"] = datetime.now(timezone.utc).isoformat()
        metadata["errors"] = [vars(item) for item in result.errors]
        profile_collected = any(name in metadata["collectors_succeeded"]
                                for name in ("profile_browser", "profile_structured", "profile_html"))
        core_complete = (profile_collected and metadata["content_collection_status"] in ("complete", "empty"))
        metadata["partial_scan"] = not core_complete
        optional_gaps = bool(metadata["collectors_skipped"] or metadata["collectors_failed"])
        optional_gaps |= any(value is None for value in
                             (result.profile.category, result.profile.followers_count,
                              result.profile.following_count, result.profile.posts_count))
        optional_gaps |= bool(result.posts and any(result.analytics[name]["available"] == 0
                                                  for name in ("likes", "comments", "views")))
        metadata["coverage"] = "partial" if optional_gaps or not core_complete else "complete"
        metadata["status"] = ("success_with_limitations" if optional_gaps else "success") if core_complete else "partial"
        export_start = time.perf_counter()
        folder = save(result, output_root)
        if config.debug and debug_files:
            debug_dir = folder / "debug"
            debug_dir.mkdir()
            for name, contents in debug_files.items():
                target = debug_dir / name
                if isinstance(contents, bytes):
                    target.write_bytes(contents)
                else:
                    target.write_text(contents, encoding="utf-8")
        metadata["timing_ms"]["export_ms"] = round((time.perf_counter() - export_start) * 1000)
        metadata["timing_ms"]["total_ms"] = round((time.perf_counter() - started_clock) * 1000)
        metadata["finished_at"] = datetime.now(timezone.utc).isoformat()
        metadata["duration_seconds"] = round(metadata["timing_ms"]["total_ms"] / 1000, 3)
        (folder / "scan_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (folder / "raw.json").write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result, folder
