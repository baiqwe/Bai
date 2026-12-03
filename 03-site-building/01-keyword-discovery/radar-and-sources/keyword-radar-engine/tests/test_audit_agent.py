"""Unit tests for the 5-layer, 26-dimension + 4-veto keyword audit agent."""

from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout

from keyword_radar.analyzers.audit_agent import (
    AUDIT_LAYER_WEIGHTS,
    DEEP_DIM_IDS,
    STANDARD_DIM_IDS,
    AuditInput,
    CompetitorSlot,
    audit_batch,
    audit_keyword,
    export_audit_csv,
    load_audit_scorecard,
    render_audit_markdown,
)
from keyword_radar.cli import main as cli_main


class AuditAgentTests(unittest.TestCase):
    def test_load_scorecard_csv_and_layer_weights(self) -> None:
        self.assertAlmostEqual(sum(AUDIT_LAYER_WEIGHTS.values()), 1.0, places=6)
        card = load_audit_scorecard()
        self.assertEqual(len(card["dimensions"]), 26)
        self.assertEqual(set(card["vetoes"].keys()), {"V1", "V2", "V3", "V4"})

    def test_four_hard_veto_rules_override_weighted_score(self) -> None:
        # V1: weakest DR > 40 (ai transcription DR 42)
        rep_v1 = audit_keyword(
            AuditInput(
                keyword="ai transcription",
                avg_monthly_searches=5400,
                latest_month_searches=5400,
                kd_score=50.7,
                competitors=[
                    CompetitorSlot(position=1, domain="rev.com", dr=82, page_type="inner"),
                    CompetitorSlot(position=8, domain="songscription.ai", dr=42, page_type="homepage"),
                ],
            )
        )
        self.assertEqual([v.code for v in rep_v1.vetoes], ["V1"])
        self.assertIsNone(rep_v1.weighted_score)
        self.assertEqual(rep_v1.verdict, "do_not_touch")

        # V2: high KD + entrenched dedicated pages (ai 3d model generator KD 95.5)
        rep_v2 = audit_keyword(
            AuditInput(
                keyword="ai 3d model generator",
                avg_monthly_searches=9900,
                latest_month_searches=9900,
                kd_score=95.5,
                competitors=[
                    CompetitorSlot(position=1, domain="meshy.ai", dr=70, page_type="homepage", slot_tag="dedicated", domain_age_days=800),
                    CompetitorSlot(position=2, domain="tripo3d.ai", dr=66, page_type="homepage", slot_tag="dedicated", domain_age_days=700),
                    CompetitorSlot(position=5, domain="magic3d.io", dr=11, page_type="homepage", slot_tag="dedicated", domain_age_days=420),
                ],
            )
        )
        self.assertIn("V2", [v.code for v in rep_v2.vetoes])
        self.assertIsNone(rep_v2.weighted_score)
        self.assertEqual(rep_v2.verdict, "do_not_touch")

        # V3: volume < 100 and NOT in new-term window (bulk ai image generator vol 40)
        rep_v3 = audit_keyword(
            AuditInput(
                keyword="bulk ai image generator",
                avg_monthly_searches=40,
                latest_month_searches=40,
                is_new_term=False,
            )
        )
        self.assertIn("V3", [v.code for v in rep_v3.vetoes])
        self.assertIsNone(rep_v3.weighted_score)
        self.assertEqual(rep_v3.verdict, "do_not_touch")

        # V4: third-party trademark used directly as brand name
        rep_v4 = audit_keyword(
            AuditInput(
                keyword="roblox thumbnail maker",
                avg_monthly_searches=880,
                latest_month_searches=1600,
                use_trademark_as_brand=True,
                trademark_term="roblox",
            )
        )
        self.assertIn("V4", [v.code for v in rep_v4.vetoes])
        self.assertIsNone(rep_v4.weighted_score)
        self.assertEqual(rep_v4.verdict, "do_not_touch")

    def test_planner_lag_new_term_not_vetoed_by_v3_and_pending_without_score(self) -> None:
        rep = audit_keyword(
            AuditInput(
                keyword="seedaudio",
                avg_monthly_searches=None,
                latest_month_searches=None,
                is_new_term=True,
                in_planner_lag_window=True,
                trends_stage="rising",
            )
        )
        self.assertEqual(rep.vetoes, [])
        self.assertEqual(rep.route, "new_term_route")
        # Missing competition hard fields (#12 & #14) -> strictly pending with NO weighted score
        self.assertIsNone(rep.weighted_score)
        self.assertEqual(rep.verdict, "pending")

        # Incomplete top-2 board with #1 DR 70 must NOT trigger false V1 veto
        rep_incomplete = audit_keyword(
            AuditInput(
                keyword="vocal remover",
                avg_monthly_searches=74000,
                latest_month_searches=74000,
                kd_score=49.8,
                competitors=[
                    CompetitorSlot(position=1, domain="vocalremover.org", dr=70, page_type="homepage", slot_tag="emd"),
                    CompetitorSlot(position=2, domain="lalal.ai", dr=73, page_type="homepage", slot_tag="dedicated"),
                ],
            )
        )
        self.assertEqual(rep_incomplete.vetoes, [])
        self.assertEqual(rep_incomplete.verdict, "pending")
        self.assertIsNone(rep_incomplete.weighted_score)

        # Wrapper-saturated new term (seedance: 6 wrapper clones) -> do_not_touch
        rep_seedance = audit_keyword(
            AuditInput(
                keyword="seedance",
                avg_monthly_searches=74000,
                is_new_term=True,
                trends_stage="declining",
                wrapper_clones_count=6,
            )
        )
        self.assertEqual(rep_seedance.verdict, "do_not_touch")
        self.assertIsNone(rep_seedance.weighted_score)

    def test_roblox_thumbnail_maker_rebrand_and_mandatory_fields(self) -> None:
        rep = audit_keyword(
            AuditInput(
                keyword="roblox thumbnail maker",
                site_type="tool",
                mode="deep",
                avg_monthly_searches=880,
                latest_month_searches=1600,
                search_intent="transactional",
                intent_confidence=0.92,
                kd_score=33.0,
                top_results_count=8,
                use_trademark_as_brand=False,
                trademark_term="roblox",
                secondary_keywords=["roblox gfx"],
                snapshot_date="2026-11-27",
                recent_new_sites_count=5,
                competitors=[
                    CompetitorSlot(position=1, domain="rothumbs.com", dr=0, monthly_traffic=99000, domain_age_days=240, page_type="homepage", slot_tag="dedicated", in_top_keywords=True, keyword_traffic=1900),
                    CompetitorSlot(position=2, domain="rovisuals.dev", dr=0, domain_age_days=180, page_type="homepage", slot_tag="dedicated", ux_percentile=19),
                    CompetitorSlot(position=3, domain="canva.com", dr=93, page_type="inner", slot_tag="authority"),
                    CompetitorSlot(position=4, domain="newthumb1.com", dr=4, domain_age_days=150, page_type="homepage", slot_tag="dedicated"),
                    CompetitorSlot(position=5, domain="newthumb2.com", dr=6, domain_age_days=210, page_type="homepage", slot_tag="dedicated"),
                    CompetitorSlot(position=6, domain="newthumb3.com", dr=8, domain_age_days=290, page_type="homepage", slot_tag="dedicated"),
                    CompetitorSlot(position=7, domain="youtube.com", dr=99, page_type="inner", slot_tag="platform"),
                    CompetitorSlot(position=8, domain="fotor.com", dr=80, page_type="inner", slot_tag="authority"),
                ],
            )
        )
        self.assertEqual(rep.vetoes, [])
        self.assertEqual(rep.verdict, "do_first")
        self.assertGreaterEqual(rep.weighted_score or 0.0, 3.2)
        # Dim #24 unread -> strictly "待调研"
        self.assertEqual(rep.pricing_status, "待调研")
        # Dim #19 trademark rebrand scored 0.0 (snapped from 2.0 on 0/3/5 discrete scale, not vetoed)
        d_map = {d.id: d for d in rep.dimensions}
        self.assertEqual(d_map[19].score, 0.0)
        self.assertEqual(d_map[12].score, 5.0)
        self.assertIn("rovisuals.dev", rep.mandatory_fields["dim12_weakest_competitor"])
        self.assertIn("19 百分位", rep.mandatory_fields["dim13_behavior_beatable"])
        self.assertIn("可争 7 席", rep.mandatory_fields["dim14_contestable_slots"])
        # Verify mode required flags
        self.assertEqual({d.id for d in rep.dimensions if d.required_in_mode}, set(DEEP_DIM_IDS))

    def test_standard_mode_and_cli_audit_exports_4_sections(self) -> None:
        batch = [
            {
                "keyword": "real estate video",
                "site_type": "tool",
                "avg_monthly_searches": 2400,
                "latest_month_searches": 2400,
                "kd_score": 55.6,
                "low_top_of_page_bid_usd": 3.28,
                "high_top_of_page_bid_usd": 9.05,
                "competitors": [
                    {"position": 1, "domain": "youtube.com", "dr": 99, "slot_tag": "platform"},
                    {"position": 2, "domain": "animoto.com", "dr": 78, "page_type": "inner"},
                    {"position": 3, "domain": "youtube.com", "dr": 99, "slot_tag": "platform"},
                    {"position": 4, "domain": "arraymedia.com", "dr": 27, "page_type": "inner"},
                    {"position": 5, "domain": "youtube.com", "dr": 99, "slot_tag": "platform"},
                    {"position": 6, "domain": "vidpros.com", "dr": 31, "page_type": "inner"},
                ],
            },
            {
                "keyword": "magi 2",
                "site_type": "tool",
                "avg_monthly_searches": 210,
                "latest_month_searches": 210,
                "is_new_term": True,
                "trends_stage": "rising",
                "kd_score": 11.8,
                "product_difficulty": "thin_wrapper_ok",
                "competitors": [
                    {"position": 4, "domain": "magi-2.si", "dr": 0, "domain_age_days": 30, "page_type": "homepage", "slot_tag": "emd"},
                ],
            },
        ]
        reports = audit_batch(batch, default_mode="standard")
        self.assertEqual(len(reports), 2)
        re_rep = next(r for r in reports if r.keyword == "real estate video")
        self.assertEqual({d.id for d in re_rep.dimensions if d.required_in_mode}, set(STANDARD_DIM_IDS))
        self.assertIn("youtube.com 占 3 席", re_rep.mandatory_fields["dim14_contestable_slots"])
        self.assertIn("[2, 4, 6]", re_rep.mandatory_fields["dim14_contestable_slots"])
        self.assertEqual(re_rep.pricing_status, "待调研")

        md = render_audit_markdown(reports)
        self.assertIn("## 一、优先级排序", md)
        self.assertIn("## 二、审核主表", md)
        self.assertIn("## 三、执行清单", md)
        self.assertIn("## 四、风险与未查项清单", md)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            batch_path = tmp_path / "batch.json"
            out_md = tmp_path / "audit.md"
            out_csv = tmp_path / "audit.csv"
            batch_path.write_text(json.dumps(batch, ensure_ascii=False), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main([
                    "audit",
                    "--batch-json",
                    str(batch_path),
                    "--mode",
                    "standard",
                    "--out-md",
                    str(out_md),
                    "--out-csv",
                    str(out_csv),
                    "--json",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["command"], "audit")
            self.assertEqual(payload["audited_count"], 2)
            self.assertTrue(out_md.exists())
            self.assertTrue(out_csv.exists())
            csv_text = export_audit_csv(reports)
            self.assertIn("real estate video", csv_text)

    def test_cli_radar_audit_one_command_bridge_offline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            env_file.write_text(
                f"RADAR_DB_PATH={tmp_path / 'radar.sqlite3'}\nRADAR_OUTPUT_DIR={tmp_path / 'out'}\n",
                encoding="utf-8",
            )
            out_md = tmp_path / "radar_audit.md"
            out_csv = tmp_path / "radar_audit.csv"
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main([
                    "--env", str(env_file),
                    "radar-audit",
                    "--keywords", "loftia wiki", "clueffy game",
                    "--offline",
                    "--mode", "standard",
                    "--out-md", str(out_md),
                    "--out-csv", str(out_csv),
                    "--json",
                ])
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(data["command"], "radar-audit")
            self.assertEqual(data["audited_count"], 2)
            self.assertTrue(out_md.exists())
            self.assertTrue(out_csv.exists())
            # Offline without cached SERP/DR -> strictly pending with no fabricated weighted score
            for item in data["items"]:
                self.assertEqual(item["verdict"], "pending")
                self.assertIsNone(item["weighted_score"])

    def test_locked_slots_excluded_from_weakest_and_missing_volume_is_pending(self) -> None:
        rep = audit_keyword(
            AuditInput(
                keyword="water heater age",
                site_type="tool",
                avg_monthly_searches=None,
                competitors=[
                    CompetitorSlot(position=1, domain="bradfordwhite.com", domain_age_days=11090, page_type="inner"),
                    CompetitorSlot(position=2, domain="building-center.org", domain_age_days=5499, page_type="inner"),
                    CompetitorSlot(position=3, domain="paloalto.gov", domain_age_days=1156, page_type="inner"),
                    CompetitorSlot(position=4, domain="reddit.com", domain_age_days=500, page_type="inner"),
                ],
            )
        )
        # Must NOT pick paloalto.gov or reddit.com as weakest displaceable competitor
        self.assertIn("building-center.org", rep.mandatory_fields["dim12_weakest_competitor"])
        self.assertNotIn("paloalto.gov", rep.mandatory_fields["dim12_weakest_competitor"])
        # Evergreen keyword without search volume must stay pending with None score
        self.assertEqual(rep.verdict, "pending")
        self.assertIsNone(rep.weighted_score)


if __name__ == "__main__":
    unittest.main()
