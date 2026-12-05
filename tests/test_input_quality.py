"""Regression tests for the 2026-12 input fixes: AIHOT client name, Follow
Builders mapping, HTML summaries, listing pages and candidate titles."""

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from adapters import aihot, follow_builders  # noqa: E402
import curate  # noqa: E402
import normalize  # noqa: E402


class AihotClientTests(unittest.TestCase):
    def test_does_not_identify_as_retired_aihot_skill(self):
        self.assertNotIn("aihot-skill", aihot.UA.lower())


class FollowBuildersTests(unittest.TestCase):
    FEED = {"x": [{"name": "Swyx", "handle": "swyx", "tweets": [
        {"text": "@poteto @mattyp https://t.co/abc", "createdAt": "2026-12-04T05:51:16.000Z",
         "url": "https://x.com/swyx/status/1", "likes": 4, "retweets": 0, "replies": 1},
        {"text": "🆕 Deep Dive on Grok Bot 1.0\n\nShe tells her bot to talk to a coworker's bot in Slack and come back with a PR. https://t.co/x",
         "createdAt": "2026-12-04T05:30:00.000Z", "url": "https://x.com/swyx/status/2", "likes": 50},
    ]}]}

    def fetch(self):
        now = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
        with mock.patch.object(follow_builders, "_get_json", return_value=self.FEED):
            return follow_builders.fetch({"feeds": ["x"]}, now - timedelta(hours=24), now)

    def test_tweets_keep_publish_time_and_skip_bare_replies(self):
        items = self.fetch()
        self.assertEqual(1, len(items))
        item = items[0]
        self.assertEqual("2026-12-04T05:30:00.000Z", item["published_at"])
        self.assertEqual("🆕 Deep Dive on Grok Bot 1.0", item["title"])
        self.assertNotIn("t.co", item["summary"])
        self.assertEqual(50, item["like_count"])

    def test_tls_verification_is_never_disabled(self):
        source = (ROOT / "scripts/adapters/follow_builders.py").read_text(encoding="utf-8")
        self.assertNotIn("_create_unverified_context", source)


class SummaryCleaningTests(unittest.TestCase):
    def test_html_is_removed_before_links(self):
        raw = ('<p><strong><a href="https://talkpython.fm/1">Talk Python: Hello Python 3.15</a></strong></p> '
               'I&#x27;m the guest on this episode about the release.')
        text = normalize.clean_summary_text(raw, max_length=200)
        self.assertNotIn("<", text)
        self.assertNotIn("href", text)
        self.assertIn("I'm the guest", text)

    def test_empty_brackets_left_by_links_are_removed(self):
        raw = 'When Matt Palmer (<a href="https://x.com/m">@m</a>) joined Cursor, he set himself a small onboarding challenge.'
        self.assertEqual("When Matt Palmer joined Cursor, he set himself a small onboarding challenge.",
                         normalize.clean_summary_text(raw, max_length=200))


class ListingPageTests(unittest.TestCase):
    def test_section_pages_are_detected(self):
        self.assertTrue(normalize.is_index_page("Announcements", "https://www.anthropic.com/news/announcements"))
        self.assertTrue(normalize.is_index_page("新闻中心", "https://example.cn/news"))
        self.assertFalse(normalize.is_index_page("Announcing Claude 5", "https://www.anthropic.com/news/claude-5"))

    def test_listing_page_is_not_normalized(self):
        raw = {"title": "Announcements", "url": "https://www.anthropic.com/news/announcements",
               "summary": "Anthropic is an AI safety and research company building reliable systems."}
        self.assertIsNone(normalize.normalize_item(raw, "news_aggregator", "2026-12-05T00:00:00+00:00", "2026-12-05"))


class CandidateTests(unittest.TestCase):
    def test_candidate_title_has_no_template_suffix(self):
        title = curate.make_topic_title({"title": "Alibaba releases Qwen4-35B-A3B", "dimension_id": "model"}, "analysis")
        self.assertEqual("Alibaba releases Qwen4-35B-A3B", title)

    def test_release_outranks_sponsor_newsletter(self):
        release = curate.calculate_impact_score("alibaba releases qwen4, an open-weight moe model", "model") \
            - curate.calculate_quality_penalty("alibaba releases qwen4, an open-weight moe model under apache 2.0")
        newsletter = curate.calculate_impact_score("november sponsors-only newsletter", "model") \
            - curate.calculate_quality_penalty("november sponsors-only newsletter for my sponsors this month")
        self.assertGreater(release, newsletter)


if __name__ == "__main__":
    unittest.main()


class AihotHttpTests(unittest.TestCase):
    """Conditional requests, schema check and the score/selected signal."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.object(aihot, "CACHE_DIR", Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def response(self, body, etag='W/"1"'):
        import io, json
        resp = mock.MagicMock()
        resp.__enter__.return_value = resp
        resp.read.return_value = json.dumps(body).encode()
        resp.headers = {"ETag": etag}
        return resp

    def test_unchanged_page_is_served_from_cache_on_304(self):
        from urllib.error import HTTPError
        body = {"schemaVersion": 1, "items": [], "page": {"hasMore": False}}
        with mock.patch.object(aihot, "urlopen", return_value=self.response(body)) as first:
            self.assertEqual(body, aihot._get_json("https://aihot.news/api/v1/items?a=1"))
        self.assertNotIn("If-none-match", first.call_args[0][0].headers)
        not_modified = HTTPError("u", 304, "Not Modified", {}, None)
        with mock.patch.object(aihot, "urlopen", side_effect=not_modified) as second:
            self.assertEqual(body, aihot._get_json("https://aihot.news/api/v1/items?a=1"))
        self.assertEqual('W/"1"', second.call_args[0][0].headers["If-none-match"])

    def test_unknown_schema_version_is_rejected(self):
        with mock.patch.object(aihot, "urlopen", return_value=self.response({"schemaVersion": 2, "items": []})):
            with self.assertRaises(RuntimeError):
                aihot._get_json("https://aihot.news/api/v1/items?b=1")

    def test_score_and_pick_become_rank_signal(self):
        picked = aihot._normalize_item({"id": "a", "score": 80, "selected": True, "links": {"original": "https://e/a"}})
        plain = aihot._normalize_item({"id": "b", "score": 80, "selected": False, "links": {"original": "https://e/b"}})
        self.assertEqual(0.9, picked["platform_engagement_percentile"])
        self.assertEqual(0.8, plain["platform_engagement_percentile"])
        self.assertIn("AIHOT 精选", picked["source_tags"])
        self.assertEqual(0.9, picked["engagement_raw"]["provider_percentile"])

    def test_rank_recalculation_keeps_provider_percentile(self):
        import collect
        self.assertEqual(0.9, collect._provider_percentile({"engagement_raw_json": '{"provider_percentile": 0.9}'}))
        self.assertIsNone(collect._provider_percentile({"engagement_raw_json": '{}'}))
