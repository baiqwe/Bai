"""Unit tests for the unified 3-stage funnel runner and CLI."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from keyword_radar.channels.base import ChannelRegistry, ChannelResult, ChannelSignal, ChannelSpec
from keyword_radar.cli import main as cli_main
from keyword_radar.config import RadarConfig
from keyword_radar.models import SerpItem, SerpSnapshot
from keyword_radar.unified_runner import run_unified_system


def _make_config(tmp_dir: Path) -> RadarConfig:
    return RadarConfig(
        db_path=tmp_dir / "test.sqlite3",
        seeds_path=Path(__file__).resolve().parent.parent / "config" / "seeds.json",
        output_dir=tmp_dir / "out",
        serper_api_key="",
        serpapi_key="fake_serp_key",
        dataforseo_login="",
        dataforseo_password="",
        google_ads_client_id="cid",
        google_ads_client_secret="csec",
        google_ads_refresh_token="rtok",
        google_ads_customer_id="1234567890",
        google_ads_developer_token="dtok",
    )


class TestUnifiedRunner(unittest.TestCase):
    def test_three_stage_funnel_outputs_and_scorecard(self) -> None:
        reg = ChannelRegistry()
        reg.register(ChannelSpec(
            channel_id="ai_day0",
            display_name="A-AI Day-0 情报",
            description="mock A",
            runner=lambda ctx: ChannelResult(
                channel_id="ai_day0",
                channel_name="A-AI Day-0 情报",
                signals=[
                    ChannelSignal(
                        keyword="HappyWan",
                        generic_term="happywan video generator",
                        channel="ai_day0",
                        source="testingcatalog_rss",
                        source_url="https://www.testingcatalog.com/happywan/",
                        evidence_text="Alibaba HappyWan video generator leak",
                        heat_score=86,
                        heat_label="TestingCatalog 首发",
                        site_type_hint="tool",
                    ),
                    ChannelSignal(
                        keyword="pytorch",
                        generic_term="pytorch",
                        channel="ai_day0",
                        source="github_recent_ai",
                        evidence_text="framework noise",
                        heat_score=70,
                    ),
                ],
                status="ok",
            ),
            order=1,
        ))
        reg.register(ChannelSpec(
            channel_id="viral_effects",
            display_name="B-病毒特效与热梗",
            description="mock B",
            runner=lambda ctx: ChannelResult(
                channel_id="viral_effects",
                channel_name="B-病毒特效与热梗",
                signals=[
                    ChannelSignal(
                        keyword="HappyWan",
                        generic_term="happywan video generator",
                        channel="viral_effects",
                        source="makeviral_trending",
                        source_url="https://makeviral.ai/templates/happywan",
                        evidence_text="HappyWan 2.1M views CapCut manual workflow",
                        heat_score=90,
                        heat_label="MakeViral 2.1M播放",
                        site_type_hint="tool",
                    ),
                ],
                status="ok",
            ),
            order=2,
        ))

        fake_ads_resp = {
            "by_keyword": {
                "happywan": {
                    "avg_monthly_searches": 1200,
                    "low_top_of_page_bid_usd": 0.45,
                    "high_top_of_page_bid_usd": 1.20,
                    "monthly_search_volumes": [
                        {"year": 2026, "month": "JANUARY", "monthly_searches": 100},
                        {"year": 2026, "month": "DECEMBER", "monthly_searches": 3600},
                    ],
                }
            }
        }
        fake_snap = SerpSnapshot(
            keyword="HappyWan",
            provider="serpapi",
            items=[
                SerpItem(position=1, title="HappyWan AI Video", url="https://happywan.ai/", domain="happywan.ai", is_homepage=True),
                SerpItem(position=2, title="Reddit HappyWan", url="https://www.reddit.com/r/ai/1", domain="reddit.com", is_homepage=False),
            ],
        )

        with tempfile.TemporaryDirectory() as td:
            cfg = _make_config(Path(td))
            with patch("keyword_radar.unified_runner.EmdChecker.check_many", return_value=[{"slug": "happywan", "live_count": 1, "recent_7d": 1, "summary": "1/6已解析: .ai(12-15)", "warnings": []}]):
                with patch("keyword_radar.unified_runner.GoogleAdsClient.fetch_historical_metrics", return_value=fake_ads_resp):
                    with patch("keyword_radar.unified_runner.SerpClient.search", return_value=fake_snap):
                        with patch("keyword_radar.unified_runner.AhrefsDrClient.fetch_batch", return_value={"happywan.ai": 12.0}):
                            res = run_unified_system(
                                cfg,
                                serp_top=1,
                                no_sync=True,
                                registry=reg,
                            )

            self.assertEqual(res["raw_total"], 3)
            self.assertEqual(res["clean_total"], 1)  # HappyWan merged, pytorch dropped
            self.assertEqual(res["ads_with_volume"], 1)
            self.assertEqual(res["serp_audited"], 1)
            self.assertEqual(res["serp_audits"][0]["weakest_competitor_domain"], "happywan.ai")
            self.assertEqual(res["serp_audits"][0]["weakest_competitor_dr"], 12.0)

            for key in ("markdown", "channels_csv", "ads_csv", "serp_csv", "scorecard_csv", "json"):
                self.assertTrue(Path(res["artifacts"][key]).exists(), f"Missing artifact {key}")

            md_text = Path(res["artifacts"]["markdown"]).read_text(encoding="utf-8")
            self.assertIn("《通道能力持续迭代面板》", md_text)
            self.assertIn("《SerpAPI + Ahrefs DR 终审明细》", md_text)
            self.assertIn("《Google Ads 核量明细》", md_text)
            self.assertIn("《分渠道找词明细》", md_text)

    def test_cli_system_run_list_channels(self) -> None:
        rc = cli_main(["system-run", "--list-channels", "--json"])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
