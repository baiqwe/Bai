"""Unit tests for the 9 pluggable discovery channels and EMD checker."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from keyword_radar.channels import ChannelContext, build_default_registry
from keyword_radar.channels.backlink_pool import load_merged_backlink_urls
from keyword_radar.channels.directory_pool import parse_directory_html
from keyword_radar.channels.new_site_radar import (
    check_robots_allowed,
    run_new_site_radar,
    validate_site_data_records,
)
from keyword_radar.channels.viral_effects import parse_makeviral_html
from keyword_radar.config import RadarConfig
from keyword_radar.emd_checker import EmdChecker, clean_emd_slug


def _make_config(tmp_dir: Path) -> RadarConfig:
    return RadarConfig(
        db_path=tmp_dir / "test.sqlite3",
        seeds_path=Path(__file__).resolve().parent.parent / "config" / "seeds.json",
        output_dir=tmp_dir / "out",
        serper_api_key="",
        serpapi_key="",
        dataforseo_login="",
        dataforseo_password="",
    )


class TestUnifiedChannels(unittest.TestCase):
    def test_default_registry_has_all_9_channels(self) -> None:
        reg = build_default_registry()
        ids = reg.channel_ids()
        expected = [
            "ai_day0",
            "viral_effects",
            "backlink_pool",
            "directory_pool",
            "pubspy_publishers",
            "new_site_radar",
            "open_communities",
            "trends_roots",
            "competitor_sitemaps",
        ]
        self.assertEqual(ids, expected)

    def test_makeviral_strips_credits_rank_and_views_noise(self) -> None:
        html = """
        <html><body>
          <a href="/templates/christmas-photobooth-ai">6 Christmas Photobooth 228 credits 1 photo</a>
          <a href="/templates/smalltown-boy-ai-dance">Video 107K views on the trend's top post Smalltown Boy From 168 credits 2 photo s</a>
          <a href="/templates/end-of-watch-locker-scene-ai-trend">Video 4M views on the trend's top post End of Watch Locker From 126 credits 1 photo</a>
        </body></html>
        """
        sigs = parse_makeviral_html(html)
        kws = [s.keyword for s in sigs]
        self.assertEqual(kws, ["Christmas Photobooth", "Smalltown Boy", "End of Watch Locker"])
        self.assertTrue(all("credit" not in k.lower() for k in kws))
        self.assertEqual(sigs[2].heat_score, 93)  # >=1M views boost

    def test_backlink_pool_merges_and_deduplicates_urls(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "a.json"
            p2 = Path(td) / "b.json"
            p1.write_text(json.dumps(["https://a.example/post", "https://b.example/post"]), encoding="utf-8")
            p2.write_text(json.dumps({"comment_pages": ["https://b.example/post", "https://c.example/post"]}), encoding="utf-8")
            merged = load_merged_backlink_urls(p1, p2)
            self.assertEqual(merged, ["https://a.example/post", "https://b.example/post", "https://c.example/post"])

    def test_directory_pool_parses_tool_links(self) -> None:
        html = """
        <html><body>
          <a href="/tools/ai-voice-cloner">AI Voice Cloner</a>
          <a href="/tools/submit">Submit</a>
          <a href="/tools/svg-bg-remover">SVG BG Remover</a>
        </body></html>
        """
        tgt = {"name": "FutureTools", "url": "https://www.futuretools.io/", "href_pattern": r"^/tools/[a-z0-9-]+/?$", "site_type": "tool"}
        sigs = parse_directory_html(html, tgt)
        self.assertEqual([s.keyword for s in sigs], ["AI Voice Cloner", "SVG BG Remover"])

    def test_new_site_radar_blocks_api_and_validates_site_data(self) -> None:
        allowed, reason = check_robots_allowed("https://newsiteradar.app/api/sites")
        self.assertFalse(allowed)
        self.assertIn("/api/", reason)

        raw = json.dumps([
            {
                "domain": "photogen.app",
                "list_date": "2026-12-16",
                "title": "PhotoGen — Free AI Portrait Generator",
                "category": "ai_tool",
                "audience": "b2c",
                "monetization": "free_ad_none",
                "quality_score": 2.1,
            },
            {
                "domain": "bad_domain",
                "list_date": "2026-12-16",
                "title": "Invalid",
            },
            {
                "domain": "xss.com",
                "list_date": "2026-12-16",
                "title": "<script>alert(1)</script>",
            },
        ])
        valid, rejected = validate_site_data_records(raw)
        self.assertEqual(len(valid), 1)
        self.assertEqual(rejected, 2)
        self.assertEqual(valid[0]["domain"], "photogen.app")

    def test_new_site_radar_429_graceful_degradation(self) -> None:
        from urllib.error import HTTPError
        with tempfile.TemporaryDirectory() as td:
            ctx = ChannelContext(config=_make_config(Path(td)), options={"new_site_radar_pages": 2, "new_site_radar_delay": 0})
            with patch("keyword_radar.channels.new_site_radar.check_robots_allowed", return_value=(True, "")):
                with patch("keyword_radar.channels.new_site_radar.request.urlopen", side_effect=HTTPError("https://newsiteradar.app/en/?page=1", 429, "Too Many Requests", {}, None)):
                    res = run_new_site_radar(ctx)
            self.assertEqual(res.status, "warn")
            self.assertTrue(any("429" in w for w in res.warnings))

    def test_emd_checker_caches_and_handles_rate_limit(self) -> None:
        self.assertEqual(clean_emd_slug("Headbop Trend AI"), "headbopai")
        checker = EmdChecker(max_workers=2)
        calls = {"rdap": 0}

        def fake_dns(dom: str) -> bool:
            return dom.endswith(".com") or dom.endswith(".app")

        def fake_rdap(dom: str, tld: str) -> tuple[str, str | None]:
            calls["rdap"] += 1
            return ("2026-12-15", None) if tld == "com" else ("", None)

        with patch.object(checker, "_check_dns_live", side_effect=fake_dns):
            with patch.object(checker, "_fetch_rdap_reg_date", side_effect=fake_rdap):
                out = checker.check_slug("headbop", cutoff_7d_str="2026-12-10")
        self.assertTrue(out["com_taken"])
        self.assertEqual(out["live_count"], 2)
        self.assertEqual(out["recent_7d"], 1)
        self.assertEqual(calls["rdap"], 2)


if __name__ == "__main__":
    unittest.main()
