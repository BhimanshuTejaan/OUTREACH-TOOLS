"""One anonymous Playwright context for profile and Light media pages."""
from __future__ import annotations

import random
import os
import time
from dataclasses import dataclass, field

from playwright.sync_api import Error as PlaywrightError, sync_playwright

from .browser_parser import content_from_browser_node, detailed_node, discover_links, highlights_from_browser, observed_profile_shape, profile_from_browser
from .models import Content, Highlight, Profile


@dataclass
class BrowserResult:
    profile: Profile | None = None
    links: list[str] = field(default_factory=list)
    posts: list[Content] = field(default_factory=list)
    highlights: list[Highlight] = field(default_factory=list)
    errors: list[tuple[str, str]] = field(default_factory=list)
    detailed_count: int = 0
    debug_files: dict[str, bytes | str] = field(default_factory=dict)
    network_metadata: list[dict] = field(default_factory=list)
    timing_ms: dict[str, int] = field(default_factory=dict)
    browser_navigations: int = 0
    post_detail_requests: int = 0
    browser_network_requests: int = 0
    blocked_resource_requests: int = 0


def collect_light(username: str, limit: int = 12, debug_browser: bool = False, debug: bool = False,
                  enrich_media: bool = False) -> BrowserResult:
    result = BrowserResult()
    start_browser = time.perf_counter()
    with sync_playwright() as playwright:
        browser = None
        bundled_browser = os.environ.get("OUTREACH_BROWSER_PATH")
        if bundled_browser:
            browser = playwright.chromium.launch(executable_path=bundled_browser, headless=not debug_browser)
        for channel in (() if browser else ("chrome", "msedge")):
            try:
                browser = playwright.chromium.launch(channel=channel, headless=not debug_browser)
                break
            except PlaywrightError:
                continue
        if browser is None:
            raise RuntimeError("Chromium could not start. Install Chrome or Microsoft Edge.")
        context = browser.new_context(viewport={"width": 1280, "height": 900}, locale="en-US")
        def count_response(response):
            if response.url.startswith(("http://", "https://")):
                result.browser_network_requests += 1
        context.on("response", count_response)
        if not debug and not debug_browser:
            def route_resource(route):
                if route.request.resource_type in ("image", "media", "font"):
                    result.blocked_resource_requests += 1
                    route.abort()
                else:
                    route.continue_()
            context.route("**/*", route_resource)
        page = context.new_page()
        result.timing_ms["browser_start_ms"] = round((time.perf_counter() - start_browser) * 1000)

        def record(response):
            if "/api/graphql" in response.url:
                result.network_metadata.append({"url": response.url.split("?", 1)[0],
                                                "status": response.status,
                                                "content_type": response.headers.get("content-type")})

        page.on("response", record)
        try:
            profile_start = time.perf_counter()
            result.browser_navigations += 1
            response = page.goto(f"https://www.instagram.com/{username}/", wait_until="domcontentloaded", timeout=30000)
            if response is None or response.status >= 400:
                raise RuntimeError(f"Browser profile page returned HTTP {response.status if response else 'no response'}")
            hrefs = _wait_for_links(page, username, 15)
            source = page.content()
            visible = page.locator("body").inner_text(timeout=10000)
            result.timing_ms["profile_browser_ms"] = round((time.perf_counter() - profile_start) * 1000)
            discovery_start = time.perf_counter()
            if debug:
                import json
                result.debug_files["profile.html"] = source
                result.debug_files["profile.png"] = page.screenshot(full_page=True)
                result.debug_files["profile_response_shape.json"] = json.dumps(observed_profile_shape(source), indent=2)
            try:
                result.profile, grid_nodes = profile_from_browser(source, visible, username)
                result.highlights = highlights_from_browser(source, result.profile)
            except ValueError as exc:
                result.errors.append(("profile_browser", str(exc)))
                grid_nodes = []
            # Structured grid edges can include items not yet rendered as DOM anchors.
            # The URL pattern is taken from observed anchors on this same profile.
            grid_urls = []
            for node in grid_nodes:
                code = node.get("code")
                if not isinstance(code, str):
                    continue
                kind = "reel" if node.get("product_type") == "clips" else "p"
                grid_urls.append(node.get("seo_canonical_url") or f"https://www.instagram.com/{username}/{kind}/{code}/")
            result.links = discover_links(grid_urls + hrefs, username)[:limit]
            result.timing_ms["content_discovery_ms"] = round((time.perf_counter() - discovery_start) * 1000)
            detail_start = time.perf_counter()
            grid_by_code = {node.get("code"): node for node in grid_nodes if node.get("code")}
            for position, link in enumerate(result.links):
                code = link.rstrip("/").split("/")[-1]
                fallback = grid_by_code.get(code)
                if fallback and result.profile:
                    item = content_from_browser_node(fallback, result.profile, "browser_profile_grid")
                    item.grid_position = position
                    result.posts.append(item)
                if not enrich_media:
                    continue
                time.sleep(random.uniform(1.2, 2.0))
                for attempt in range(2):
                    media_page = context.new_page()
                    media_page.on("response", record)
                    try:
                        result.browser_navigations += 1
                        result.post_detail_requests += 1
                        response = media_page.goto(link, wait_until="domcontentloaded", timeout=30000)
                        if response is None or response.status >= 400:
                            raise RuntimeError(f"HTTP {response.status if response else 'no response'}")
                        node = _wait_for_media_node(media_page, code, 10)
                        if node is None:
                            if attempt == 0:
                                time.sleep(2)
                                continue
                            raise ValueError("No public media details in rendered page")
                        if result.profile:
                            detail = content_from_browser_node(node, result.profile, "browser_media_page")
                            detail.grid_position = position
                            result.posts = [x for x in result.posts if x.shortcode != code]
                            result.posts.append(detail)
                            result.detailed_count += 1
                        break
                    except (PlaywrightError, RuntimeError, ValueError) as exc:
                        result.errors.append(("media_page", f"{code}: {exc}"))
                        if debug and "failed_media.html" not in result.debug_files:
                            try:
                                result.debug_files["failed_media.html"] = media_page.content()
                                result.debug_files["failed_media.png"] = media_page.screenshot(full_page=True)
                            except PlaywrightError:
                                pass
                        break
                    finally:
                        media_page.close()
            result.timing_ms["content_detail_ms"] = round((time.perf_counter() - detail_start) * 1000)
            if debug:
                import json
                result.debug_files["discovered_links.json"] = json.dumps(result.links, indent=2)
                result.debug_files["network_metadata.json"] = json.dumps(result.network_metadata, indent=2)
        finally:
            context.close()
            browser.close()
    order = {url.rstrip("/").split("/")[-1]: position for position, url in enumerate(result.links)}
    result.posts.sort(key=lambda item: order.get(item.shortcode, len(order)))
    return result


def _wait_for_links(page, username: str, timeout_seconds: float) -> list[str]:
    deadline = time.monotonic() + timeout_seconds
    hrefs: list[str] = []
    while time.monotonic() < deadline:
        hrefs = page.locator("a[href]").evaluate_all("els => els.map(el => el.href)")
        if discover_links(hrefs, username):
            break
        time.sleep(0.3)
    return hrefs


def _wait_for_media_node(page, code: str, timeout_seconds: float) -> dict | None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        node = detailed_node(page.content(), code)
        if node is not None:
            return node
        time.sleep(0.3)
    return None
