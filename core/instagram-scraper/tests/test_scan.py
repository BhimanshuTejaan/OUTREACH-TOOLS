import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json

from instagram_scraper.analytics import partition_posts, summarize, unique_items
from instagram_scraper.browser_client import BrowserResult
from instagram_scraper.browser_parser import content_from_browser_node, detailed_node, discover_links, highlights_from_browser, parse_count, profile_from_browser
from instagram_scraper.config import for_mode
from instagram_scraper.engine import scan_profile
from instagram_scraper.media_enrichment import EnrichmentResult, enrich_content_http
from instagram_scraper.export import link_label, render_report, short_number
from instagram_scraper.models import Content, Highlight, Profile, Scan
from instagram_scraper.parser import content_from_node, profile_from_html, profile_from_web
from instagram_scraper.username import normalize_username
from instagram_scraper.text_tags import hashtags, mentions


class ScanTests(unittest.TestCase):
    def test_usernames(self):
        self.assertEqual(normalize_username("@Example.Name"), "example.name")
        self.assertEqual(normalize_username("https://www.instagram.com/Example.Name/?hl=en"), "example.name")
        for value in ("https://evil.com/example", "instagram.com/p/abc", "a!bad"):
            with self.assertRaises(ValueError):
                normalize_username(value)

    def test_structured_normalization_and_missing_metrics(self):
        node = {"id": "3", "shortcode": "ABC", "__typename": "GraphVideo", "product_type": "clips",
                "taken_at_timestamp": 1700000000, "video_view_count": 0,
                "edge_media_preview_like": {"count": 42},
                "edge_media_to_caption": {"edges": [{"node": {"text": "Hello #One\n@Jane"}}]}}
        source = {"data": {"user": {"username": "example", "id": "10", "edge_followed_by": {"count": 100},
                                    "edge_owner_to_timeline_media": {"count": 1, "edges": [{"node": node}]}}}}
        profile, nodes = profile_from_web(source, "example")
        post = content_from_node(nodes[0], profile)
        self.assertEqual(post.type, "REEL")
        self.assertEqual(post.views, 0)
        self.assertIsNone(post.comments)
        self.assertEqual(post.hashtags, ["One"])
        self.assertFalse(post.metric_availability["comments"])
        self.assertEqual(profile.followers_count, 100)

    def test_html_does_not_invent_exact_counts(self):
        source = '<meta property="og:title" content="Test (@test) • Instagram" /><meta name="description" content="1.2M Followers, 10 Following, 20 Posts - Instagram (@test) on Instagram: &quot;Bio&quot;" />'
        profile = profile_from_html(source, "test")
        self.assertEqual(profile.full_name, "Test")
        self.assertEqual(profile.biography, "Bio")
        self.assertIsNone(profile.followers_count)

    def test_analytics_deduplication_and_zero_denominator(self):
        a = Content(id="1", shortcode="A", type="REEL", views=100, likes=10, comments=None, timestamp=100000)
        b = Content(id="1", shortcode="A", views=100)
        c = Content(id="2", shortcode="B", type="IMAGE", views=0, likes=0, comments=0, timestamp=200000)
        self.assertEqual(len(unique_items([a, b, c])), 2)
        stats = summarize([a, b, c], followers=0)
        self.assertEqual(stats["items_scanned"], 2)
        self.assertEqual(stats["views"]["median"], 50)
        self.assertEqual(stats["views"]["min"], 0)
        self.assertIsNone(stats["ratios"]["views_per_follower_median"])

    def test_scan_pipeline_exports_compact_and_raw(self):
        node = {"id": "3", "shortcode": "ABC", "__typename": "GraphVideo", "product_type": "clips",
                "taken_at_timestamp": 1700000000, "video_view_count": 120,
                "edge_media_preview_like": {"count": 12}, "edge_media_to_comment": {"count": 0},
                "edge_media_to_caption": {"edges": [{"node": {"text": "A long full caption\nwith #tags"}}]}}
        source = {"data": {"user": {"username": "example", "id": "10", "edge_followed_by": {"count": 100},
                                    "edge_owner_to_timeline_media": {"count": 1, "edges": [{"node": node}]}}}}
        with TemporaryDirectory() as temp, patch("instagram_scraper.engine.PublicClient") as client, patch("instagram_scraper.engine.collect_light") as browser, patch("instagram_scraper.engine.enrich_content_http") as enrichment:
            client.return_value.profile_html.return_value = '<meta property="og:title" content="Example (@example) • Instagram" />'
            client.return_value.profile_json.return_value = source
            client.return_value.requests_count = 2
            browser.return_value = BrowserResult(profile=Profile(username="example", profile_url="https://www.instagram.com/example/", posts_count=1),
                                                 links=["https://www.instagram.com/example/reel/ABC/"],
                                                 posts=[Content(id="3", shortcode="ABC", type="REEL", likes=12, comments=0, views=120, timestamp=1700000000,
                                                                caption="A long full caption\nwith #tags")], detailed_count=1)
            enrichment.return_value = EnrichmentResult()
            scan, folder = scan_profile("example", for_mode("light"), Path(temp), "example")
            raw = json.loads((folder / "raw.json").read_text(encoding="utf-8"))
            report = (folder / "report.txt").read_text(encoding="utf-8")
            self.assertEqual(raw["posts"][0]["caption"], "A long full caption\nwith #tags")
            self.assertEqual(raw["analytics"]["views"]["median"], 120)
            self.assertNotIn("ABC", report)
            self.assertIn("A long full caption", report)
            self.assertIn("status=success_with_limitations", report)
            self.assertEqual(raw["scan_metadata"]["coverage"], "partial")
            self.assertFalse(raw["scan_metadata"]["partial_scan"])
            self.assertEqual(raw["scan_metadata"]["content_collection_status"], "complete")
            self.assertTrue((folder / "scan_metadata.json").exists())

    def test_browser_response_shape_and_no_false_zero(self):
        profile_source = ('<meta property="og:title" content="Example (@example) • Instagram">'
                          '<meta property="og:description" content="3 Followers, 5 Following, 9 Posts - Example">'
                          '<script type="application/json">{"data":{"xig_user_by_username":{"username":"example","full_name":"Example",'
                          '"follower_count":3,"following_count":4,"biography":"A bio","polaris_ordered_timeline_connection":'
                          '{"edges":[{"node":{"code":"ABC","media_type":2,"product_type":"clips","caption":{"text":"Full caption"}}}]}}}}</script>')
        profile, nodes = profile_from_browser(profile_source, "example\n3 followers\n4 following", "example")
        self.assertEqual((profile.posts_count, profile.followers_count, profile.following_count), (9, 3, 4))
        self.assertEqual(profile.biography, "A bio")
        self.assertEqual(len(nodes), 1)
        links = discover_links(["https://www.instagram.com/example/reel/ABC/", "https://www.instagram.com/example/reel/ABC/"], "example")
        self.assertEqual(len(links), 1)
        post_source = ('<script type="application/json">{"data":{"xig_polaris_media":{"code":"ABC",'
                       '"if_not_gated_logged_out":{"code":"ABC","pk":"5","media_type":2,"product_type":"clips",'
                       '"caption":{"text":"Full caption"},"taken_at":1700000000,"like_count":2,"comment_count":0}}}}</script>')
        post = content_from_browser_node(detailed_node(post_source, "ABC"), profile, "browser_media_page")
        self.assertEqual((post.likes, post.comments, post.views), (2, 0, None))
        self.assertEqual(parse_count("18.4K"), 18400)

    def test_free_highlights_and_manifest_duration(self):
        source = ('<script type="application/json">{"xig_user_by_username":{"username":"example",'
                  '"lox_highlights_connection":{"page_info":{"has_next_page":true},"edges":'
                  '[{"node":{"id":"42","title":"Results","cover_media_cropped_thumbnail_url":"https://example.com/cover"}}]}}}</script>')
        profile = Profile(username="example", profile_url="https://www.instagram.com/example/")
        highlights = highlights_from_browser(source, profile)
        self.assertEqual((len(highlights), highlights[0].title, profile.highlight_count), (1, "Results", None))
        self.assertEqual((profile.highlight_visible_count, profile.highlight_collection_status,
                          profile.highlight_list_complete), (1, "partial", False))
        self.assertEqual(highlights[0].cover_url, "https://example.com/cover")
        complete = source.replace('"has_next_page":true', '"has_next_page":false')
        self.assertEqual(len(highlights_from_browser(complete, profile)), profile.highlight_count)
        self.assertEqual((profile.highlight_collection_status, profile.highlight_list_complete), ("complete", True))
        empty = complete.replace('[{"node":{"id":"42","title":"Results","cover_media_cropped_thumbnail_url":"https://example.com/cover"}}]', '[]')
        self.assertEqual(highlights_from_browser(empty, profile), [])
        self.assertEqual((profile.highlight_count, profile.highlight_visible_count), (0, 0))
        post = content_from_browser_node({"code": "ABC", "media_type": 2, "product_type": "clips",
                                          "video_dash_manifest": '<MPD mediaPresentationDuration="PT1M3.087166S" />',
                                          "like_count": 0, "comment_count": None}, profile, "http_media_document")
        self.assertAlmostEqual(post.duration_seconds, 63.087166)
        self.assertEqual((post.likes, post.comments), (0, None))

    def test_source_profile_and_pin_fields_when_present(self):
        source = ('<script type="application/json">{"xig_user_by_username":{"username":"example",'
                  '"full_name":"Example","is_business_account":false,"category_name":"Education",'
                  '"highlight_reel_count":22,"lox_highlights_connection":{"page_info":{"has_next_page":true},'
                  '"edges":[{"node":{"id":"1","title":"Results"}}]}}}</script>')
        profile, _ = profile_from_browser(source, "", "example")
        highlights = highlights_from_browser(source, profile)
        self.assertEqual((profile.business, profile.category, profile.highlight_count, len(highlights)),
                         (False, "Education", 22, 1))
        item = content_from_browser_node({"code": "PIN", "media_type": 2, "product_type": "clips",
                                          "is_pinned": True, "view_count": 658, "play_count": 1597},
                                         profile, "http_media_document")
        self.assertEqual((item.pinned, item.views, item.plays), (True, 658, 1597))

    def test_unicode_caption_tags(self):
        caption = "Try #स्वास्थ्य and #Fitness. Ask @coach.name or @अंजलि; #Fitness"
        self.assertEqual(hashtags(caption), ["स्वास्थ्य", "Fitness"])
        self.assertEqual(mentions(caption), ["coach.name", "अंजलि"])

    def test_http_enrichment_deduplicates_and_stops_after_rate_limit(self):
        owner = Profile(username="example", profile_url="https://www.instagram.com/example/")
        item = Content(shortcode="ABC", url="https://www.instagram.com/example/p/ABC/", type="IMAGE")
        source = ('<script type="application/json">{"xig_polaris_media":{"code":"ABC",'
                  '"if_not_gated_logged_out":{"code":"ABC","like_count":0,"comment_count":2}}}</script>')
        with patch("instagram_scraper.media_enrichment.requests.Session.get") as get:
            get.return_value.status_code = 200
            get.return_value.text = source
            result = enrich_content_http([item, item], owner, workers=1)
            self.assertEqual((result.requests, len(result.posts), result.posts[0].likes), (1, 1, 0))
            self.assertEqual(get.call_count, 1)
        with patch("instagram_scraper.media_enrichment.requests.Session.get") as get:
            get.return_value.status_code = 429
            result = enrich_content_http([item, Content(shortcode="DEF", url="https://www.instagram.com/p/DEF/")], owner, workers=1)
            self.assertTrue(result.rate_limited)
            self.assertEqual(result.requests, 1)
        complete = Content(shortcode="XYZ", url="https://www.instagram.com/p/XYZ/", type="IMAGE",
                           caption="Already present", likes=0, comments=0)
        with patch("instagram_scraper.media_enrichment.requests.Session.get") as get:
            self.assertEqual(enrich_content_http([complete], owner).requests, 0)
            get.assert_not_called()

    def test_old_grid_item_excluded_from_recent_cadence(self):
        days = ["2026-03-27", "2026-09-28", "2026-09-27", "2026-09-26", "2026-09-25"]
        posts = [Content(shortcode=str(n), published_at=day, grid_position=n, likes=n * 10)
                 for n, day in enumerate(days)]
        pinned, recent = partition_posts(posts)
        self.assertEqual([x.shortcode for x in pinned], ["0"])
        self.assertIsNone(pinned[0].pinned)
        self.assertEqual(pinned[0].recency_role, "suspected_pinned")
        self.assertEqual([x.published_at for x in recent], days[1:])
        stats = summarize(posts, 100)
        self.assertEqual(stats["date_range"], {"oldest": "2026-09-25", "newest": "2026-09-28"})
        self.assertEqual(stats["likes"]["max"], 40)
        self.assertEqual(stats["posts_per_week"], 7)

    def test_compact_numbers(self):
        self.assertEqual([short_number(x) for x in (1397718, 163877, 67596, 5438)],
                         ["1.40M", "163.9K", "67.6K", "5.4K"])
        self.assertEqual(short_number(1142), "1.1K")

    def test_compact_report_omits_missing_fields_and_marks_possible_pin(self):
        posts = [Content(shortcode=str(n), published_at=day, grid_position=n, type="IMAGE",
                         caption="A full caption\nwith more details")
                 for n, day in enumerate(("2026-03-27", "2026-09-28", "2026-09-27", "2026-09-26"))]
        profile = Profile(username="example", profile_url="https://www.instagram.com/example/",
                          full_name="Example", followers_count=1142, verified=False,
                          external_links=["https://www.youtube.com/@example", "https://unknown.example/path"])
        metadata = {"mode": "light", "status": "success_with_limitations", "content_collection_status": "complete",
                    "content_items_requested": 4, "collectors_skipped": ["highlight_contents_not_scanned_in_light"]}
        scan = Scan(metadata, profile, posts=posts, analytics=summarize(posts, 1142))
        report = render_report(scan)
        self.assertIn("@example | Example\n", report)
        self.assertIn("followers=1.1K verified=false", report)
        self.assertIn("links=YouTube | unknown.example", report)
        self.assertIn("OUT-OF-SEQUENCE / POSSIBLE PIN\n01 | 2026-03-27", report)
        self.assertIn("recent_range=2026-09-26..2026-09-28", report)
        self.assertIn("sample=3 recent posts", report)
        self.assertIn("possible_pins_excluded=1", report)
        self.assertIn("likes/comments unavailable in Light Scan", report)
        self.assertNotIn("P1?", report)
        self.assertNotIn(" | ?", report)
        self.assertNotIn("shortcode", report)
        self.assertEqual(link_label("https://www.tiktok.com/@example"), "TikTok")

    def test_partial_highlights_are_counted_without_inventing_total(self):
        highlights = [Highlight(id=str(n), title=f"Title {n}", order=n) for n in range(10)]
        profile = Profile(username="example", profile_url="https://www.instagram.com/example/",
                          highlight_count=None, highlight_visible_count=10,
                          highlight_collection_status="partial", highlight_list_complete=False)
        metadata = {"mode": "light", "status": "success_with_limitations", "content_collection_status": "empty",
                    "content_items_requested": 12, "collectors_skipped": ["highlight_contents_not_scanned_in_light"]}
        scan = Scan(metadata, profile, highlights=highlights, analytics=summarize([], None))
        report = render_report(scan)
        self.assertIn("highlights>=10", report)
        self.assertIn("highlight_titles=Title 0 | Title 1 | Title 2 | Title 3 | Title 4 | +5 collected", report)
        self.assertIn("Highlight list incomplete", report)
        self.assertNotIn("Highlight count unavailable", report)
        self.assertIsNone(scan.to_dict()["profile"]["highlight_count"])
        self.assertEqual(len(scan.to_dict()["highlights"]), 10)
        profile.highlight_count = 22
        report = render_report(scan)
        self.assertIn("highlights=22", report)
        self.assertIn("+17 more", report)

    def test_complete_highlight_collection_sets_exact_total(self):
        nodes = [{"node": {"id": str(n), "title": f"Title {n}", "cover_media_cropped_thumbnail_url": None}}
                 for n in range(22)]
        payload = {"xig_user_by_username": {"username": "example", "lox_highlights_connection":
                   {"page_info": {"has_next_page": False}, "edges": nodes}}}
        source = '<script type="application/json">' + json.dumps(payload) + '</script>'
        profile = Profile(username="example", profile_url="https://www.instagram.com/example/")
        highlights = highlights_from_browser(source, profile)
        self.assertEqual((len(highlights), profile.highlight_count, profile.highlight_visible_count), (22, 22, 22))
        self.assertEqual(profile.highlight_collection_status, "complete")
        metadata = {"mode": "light", "status": "success", "content_collection_status": "empty",
                    "content_items_requested": 12, "collectors_skipped": []}
        report = render_report(Scan(metadata, profile, highlights=highlights, analytics=summarize([], None)))
        self.assertIn("highlights=22", report)
        self.assertIn("+17 more", report)
        missing = Profile(username="example", profile_url="https://www.instagram.com/example/")
        self.assertEqual(highlights_from_browser('<html></html>', missing), [])
        self.assertEqual((missing.highlight_count, missing.highlight_collection_status), (None, "unavailable"))

    def test_failed_collection_does_not_report_zero_posts(self):
        metadata = {"mode": "light", "status": "partial", "content_collection_status": "failed",
                    "content_items_requested": 12, "collectors_skipped": []}
        scan = Scan(metadata, Profile(username="example", profile_url="https://www.instagram.com/example/"),
                    analytics=summarize([], None))
        report = render_report(scan)
        self.assertIn("items=unavailable", report)
        self.assertNotIn("items=0/12", report)


if __name__ == "__main__":
    unittest.main()
