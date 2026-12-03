from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from keyword_radar.collectors.csv_importer import CsvKeywordImporter
from keyword_radar.db import RadarDB
from keyword_radar.integrations.gefei_bridge import build_site_brief
from keyword_radar.models import KeywordScore, SerpItem, SerpSnapshot
from keyword_radar.pipeline import _coerce_keyword_score
from keyword_radar.research import enrich


class ResearchEvidenceTest(TestCase):
    def test_community_quote_and_ranked_page_survive_score_reload_and_brief(self):
        with TemporaryDirectory() as tmp, RadarDB(":memory:") as db:
            path = Path(tmp) / "community.csv"
            path.write_text("keyword,source_url,demand_evidence,missing_feature_gap\n"
                            "hourly blocker,https://example.com/thread,Reset every hour,hourly reset\n")
            (signal, metrics), = CsvKeywordImporter().import_file(path)
            self.assertIsNone(metrics)
            db.upsert_signal(signal)
            score = KeywordScore(signal.keyword, "tool", "unknown", 60, 50, 60, 50, "watch")
            serp = SerpSnapshot(signal.keyword, items=[
                SerpItem(1, "Blocker", "https://example.org/tool", "example.org",
                         detected_intent="online_tool")
            ])
            enrich(score, db.get_signals_for_keyword(signal.keyword), serp)
            db.save_score(score)
            stored = _coerce_keyword_score(db.list_top_candidates()[0])
            brief = build_site_brief(stored, None, serp)
            self.assertEqual(brief.demand_source_url, signal.source_url)
            self.assertIn("Reset every hour", brief.brief_markdown)
            self.assertEqual(brief.ranking_tool_pages[0]["url"], serp.items[0].url)
            self.assertIn("hourly reset", brief.unverified_assumptions)
            self.assertEqual(brief.verified_gaps, [])
