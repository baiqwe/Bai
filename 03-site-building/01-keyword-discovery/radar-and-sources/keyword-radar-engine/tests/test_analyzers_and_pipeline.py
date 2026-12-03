"""Unit and integration tests for keyword_radar analyzers, GeFei bridge, pipeline, and CLI."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from keyword_radar.analyzers import (
    classify_site_type,
    determine_strategy_path,
    evaluate_six_gates,
    extract_core_keyword,
    generate_multilingual_angles,
    generate_small_expressions,
    generate_typo_variants,
    generate_user_questions,
    score_candidate,
    suggest_inner_pages,
)
from keyword_radar.cli import main as cli_main
from keyword_radar.config import RadarConfig, load_seeds
from keyword_radar.db import RadarDB
from keyword_radar.integrations import (
    build_site_brief,
    export_briefs_json_and_md,
    prepare_domain_batch,
)
from keyword_radar.models import (
    KeywordScore,
    RawSignal,
    SerpItem,
    SerpSnapshot,
    TrendReport,
)
from keyword_radar.pipeline import (
    GoogleAdsApiError,
    GoogleAdsAuthError,
    GoogleAdsCustomerError,
    KeywordRadarPipeline,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SEEDS_PATH = REPO_ROOT / "config" / "seeds.json"


def _make_serp(
    keyword: str,
    intents: list[str],
    *,
    provider: str = "serper",
    kd: float | None = 18.0,
    volume: int | None = 40000,
    young_indices: set[int] | None = None,
    homepage_indices: set[int] | None = None,
    domains: list[str] | None = None,
) -> SerpSnapshot:
    young_indices = young_indices or set()
    homepage_indices = homepage_indices or set()
    items: list[SerpItem] = []
    for idx, intent in enumerate(intents, start=1):
        domain = domains[idx - 1] if domains and idx - 1 < len(domains) else f"niche{idx}.com"
        is_hp = (idx - 1) in homepage_indices
        url = f"https://{domain}/" if is_hp else f"https://{domain}/{keyword.replace(' ', '-')}"
        items.append(
            SerpItem(
                position=idx,
                title=f"{keyword.title()} Result {idx}",
                url=url,
                domain=domain,
                snippet=f"Explore {keyword} details",
                is_homepage=is_hp,
                detected_intent=intent,  # type: ignore[arg-type]
                domain_age_days=120 if (idx - 1) in young_indices else 1200,
            )
        )
    return SerpSnapshot(
        keyword=keyword,
        items=items,
        autocomplete=[f"{keyword} online", f"{keyword} free", f"{keyword} for beginners"],
        related_searches=[f"{keyword} tips", f"best {keyword} alternative"],
        people_also_ask=[f"Is {keyword} free", f"How to use {keyword}"],
        search_volume_us=volume,
        keyword_difficulty=kd,
        provider=provider,
    )


class TestSeedsConfig(unittest.TestCase):
    def test_seeds_json_loads_all_site_types_and_watchlist(self) -> None:
        seeds = load_seeds(SEEDS_PATH)
        for st in ("game", "tool", "guide"):
            self.assertIn(st, seeds)
            self.assertTrue(seeds[st]["sitemaps"])
            for entry in seeds[st]["sitemaps"]:
                self.assertIn("url", entry)
                self.assertEqual(entry["site_type"], st)
        self.assertIn("trademark_watchlist", seeds)
        self.assertIn("openai", seeds["trademark_watchlist"])
        self.assertIn("minecraft", seeds["trademark_watchlist"])
        self.assertEqual(
            seeds.get("open_sources"),
            [
                "steam_trending",
                "roblox_trending",
                "knowyourmeme_trending",
                "hn_show",
                "community_pain_point",
                "github_recent_ai",
            ],
        )
        self.assertEqual(seeds["pubspy"]["publisher_cluster_days"], 90)
        self.assertEqual(seeds["pubspy"]["publisher_min_traffic"], 5000)
        game_names = {entry["name"] for entry in seeds["game"]["sitemaps"]}
        guide_names = {entry["name"] for entry in seeds["guide"]["sitemaps"]}
        self.assertNotIn("Itch.io", game_names)
        self.assertNotIn("PCGamer", guide_names)

    def test_seeds_json_has_51_tool_roots(self) -> None:
        seeds = load_seeds(SEEDS_PATH)
        tool_roots = seeds.get("tool_roots", [])
        self.assertEqual(len(tool_roots), 51)
        self.assertEqual(len(set(tool_roots)), 51)
        self.assertTrue(set(tool_roots).issubset(set(seeds["tool"]["suffixes"])))


class TestClassifier(unittest.TestCase):
    def test_serp_classifies_game_tool_guide(self) -> None:
        game_serp = _make_serp(
            "sprunki phase 5",
            ["playable_game"] * 6 + ["guide_wiki", "video", "playable_game", "playable_game"],
        )
        st, intent, reasons = classify_site_type("sprunki phase 5", serp=game_serp)
        self.assertEqual(st, "game")
        self.assertEqual(intent, "playable_game")
        self.assertTrue(reasons)

        tool_serp = _make_serp(
            "svg wave generator",
            ["online_tool"] * 7 + ["guide_wiki"] * 3,
        )
        st2, intent2, _ = classify_site_type("svg wave generator", serp=tool_serp)
        self.assertEqual(st2, "tool")
        self.assertEqual(intent2, "online_tool")

        guide_serp = _make_serp(
            "anime vanguards codes",
            ["guide_wiki"] * 8 + ["video", "video"],
        )
        st3, intent3, _ = classify_site_type("anime vanguards codes", serp=guide_serp)
        self.assertEqual(st3, "guide")
        self.assertEqual(intent3, "guide_wiki")

    def test_rejects_app_store_and_video_dominated_serp(self) -> None:
        app_serp = _make_serp(
            "capcut mobile",
            ["download_or_app"] * 7 + ["video"] * 3,
            domains=["play.google.com", "apps.apple.com", "apkpure.com"] + ["softonic.com"] * 7,
        )
        st, intent, _ = classify_site_type("capcut mobile", serp=app_serp)
        self.assertEqual(st, "reject")
        self.assertEqual(intent, "download_or_app")

        vid_serp = _make_serp(
            "funny cat compilation",
            ["video"] * 9 + ["download_or_app"],
        )
        st2, intent2, _ = classify_site_type("funny cat compilation", serp=vid_serp)
        self.assertEqual(st2, "reject")
        self.assertEqual(intent2, "video")

    def test_unconfigured_serp_falls_back_to_heuristics_and_hint(self) -> None:
        empty_serp = SerpSnapshot(keyword="json schema validator", provider="unconfigured")
        st, intent, _ = classify_site_type("json schema validator", serp=empty_serp)
        self.assertEqual(st, "tool")
        self.assertEqual(intent, "online_tool")

        # Unknown term falls back to hint cleanly
        st2, intent2, _ = classify_site_type(
            "nebula drift", serp=SerpSnapshot(keyword="nebula drift", provider="unconfigured"), hint="game"
        )
        self.assertEqual(st2, "game")
        self.assertEqual(intent2, "playable_game")

        # Hard negative keyword rejected offline
        st3, _, _ = classify_site_type("cool game mod apk", serp=None)
        self.assertEqual(st3, "reject")

    def test_rejects_numeric_news_weather_deals_and_unknown_without_hint(self) -> None:
        unconfigured = SerpSnapshot(keyword="x", provider="unconfigured")
        for noisy_kw in (
            "2",
            "100001",
            "prime minister announces emergency transit summit in capital city today",
            "weather",
            "cyber monday deals",
            "black friday deals",
            "iran news",
            "israel",
            "mta",
            "public holidays",
            "starbucks menu",
            "netflix login",
            "arresto",
            "son in law",
        ):
            st, intent, reasons = classify_site_type(noisy_kw, serp=unconfigured, hint=None)
            self.assertEqual(st, "reject", msg=f"Expected reject for {noisy_kw!r}, got {st!r}")
            self.assertEqual(intent, "unknown", msg=f"Expected unknown intent for {noisy_kw!r}")
            self.assertTrue(reasons)

        st_unk, intent_unk, reasons_unk = classify_site_type("nebula drift", serp=None, hint=None)
        self.assertEqual(st_unk, "reject")
        self.assertEqual(intent_unk, "unknown")
        self.assertEqual(reasons_unk, ["No web game/tool/guide intent signals detected"])


class TestQueryExpander(unittest.TestCase):
    def test_extract_core_keyword_strips_noise(self) -> None:
        self.assertEqual(extract_core_keyword("Free Online JSON Formatter 2025"), "json formatter")
        self.assertEqual(extract_core_keyword("Slope Game Unblocked v1.2"), "slope game")
        self.assertEqual(extract_core_keyword("sprunki phase 3 no download"), "sprunki phase 3")

    def test_generate_small_expressions_contains_core(self) -> None:
        exprs = generate_small_expressions(
            "image background remover",
            "tool",
            autocomplete=[
                "image background remover no watermark",
                "image background remover for ecommerce",
                "image background remover mod apk",
                "unrelated photoshop tutorial",
            ],
            related=["image background remover hd"],
        )
        self.assertIn("image background remover no watermark", exprs)
        self.assertIn("image background remover for ecommerce", exprs)
        self.assertNotIn("image background remover mod apk", exprs)
        self.assertNotIn("unrelated photoshop tutorial", exprs)
        for e in exprs:
            self.assertIn("image background remover", e.lower())

    def test_generate_user_questions_and_inner_pages_stay_on_topic(self) -> None:
        qs = generate_user_questions("pixel art maker", "tool", paa=["Is pixel art maker free"])
        self.assertTrue(any(q == "Is pixel art maker free?" for q in qs))
        self.assertGreaterEqual(len(qs), 4)

        pages = suggest_inner_pages(
            "pixel art maker",
            "tool",
            related=["pixel art maker sprite sheet", "best video editing software 2025"],
            rising=["pixel art maker palette presets", "minecraft apk download"],
        )
        self.assertIn("pixel art maker sprite sheet", pages)
        self.assertIn("pixel art maker palette presets", pages)
        self.assertNotIn("best video editing software 2025", pages)
        self.assertNotIn("minecraft apk download", pages)

    def test_generate_typo_variants_and_multilingual_angles(self) -> None:
        typos_compound = generate_typo_variants("slotbound", max_variants=8)
        self.assertIn("slot bound", typos_compound)
        self.assertIn("slot-bound", typos_compound)
        self.assertNotIn("slotbound", typos_compound)
        self.assertLessEqual(len(typos_compound), 8)

        typos_spaced = generate_typo_variants("slot bound", max_variants=8)
        self.assertIn("slotbound", typos_spaced)
        self.assertIn("slot-bound", typos_spaced)
        self.assertNotIn("slot bound", typos_spaced)

        typos_double = generate_typo_variants("letter puzzle", max_variants=8)
        self.assertTrue(any("leter" in t or "puzle" in t for t in typos_double))

        angles = generate_multilingual_angles("svg wave generator", "tool")
        self.assertEqual([a["lang"] for a in angles], ["es", "pt", "fr", "de", "ja"])
        for angle in angles:
            self.assertIn("market", angle)
            self.assertIn("note", angle)
            self.assertIn("svg wave generator", angle["note"].lower())


class TestScorer(unittest.TestCase):
    def test_new_term_fast_track_go_new_site(self) -> None:
        seeds = load_seeds(SEEDS_PATH)
        trend = TrendReport(
            keyword="flux prompt enhancer",
            recent_7d_slope=0.35,
            is_new_term=True,
            ratio_vs_gpts=0.75,
            estimated_daily_searches=3750,
            series_12m=[0, 0, 0, 0, 0, 0, 0, 12, 35, 68, 92, 100],
            provider="serpapi",
        )
        serp = _make_serp(
            "flux prompt enhancer",
            ["online_tool"] * 7 + ["guide_wiki"] * 3,
            kd=16.0,
            volume=None,
            young_indices={1, 4},
        )
        sc = score_candidate("flux prompt enhancer", "tool", trend=trend, serp=serp, seeds=seeds)
        self.assertEqual(sc.freshness, "new")
        self.assertEqual(sc.verdict, "go_new_site")
        self.assertGreaterEqual(sc.total_score, 70.0)
        self.assertFalse(sc.trademark_risk)
        self.assertTrue(sc.domain_candidates)
        for dom in sc.domain_candidates:
            self.assertFalse(dom.endswith((".xyz", ".top", ".online", ".site")))

    def test_evergreen_high_volume_low_kd_and_trademark_handling(self) -> None:
        seeds = load_seeds(SEEDS_PATH)
        trend = TrendReport(
            keyword="minecraft potion chart",
            recent_7d_slope=0.02,
            is_new_term=False,
            series_12m=[65, 70, 68, 72, 75, 74, 71, 69, 73, 76, 74, 75],
            provider="serpapi",
        )
        serp = _make_serp(
            "minecraft potion chart",
            ["guide_wiki"] * 9 + ["video"],
            kd=24.0,
            volume=45000,
            young_indices={2},
        )
        sc = score_candidate("minecraft potion chart", "guide", trend=trend, serp=serp, seeds=seeds)
        self.assertEqual(sc.freshness, "evergreen")
        self.assertTrue(sc.trademark_risk)
        # Trademark risk prevents blind go_new_site, nudging to inner_page_first
        self.assertEqual(sc.verdict, "inner_page_first")
        self.assertTrue(any("guide" in d or "wiki" in d for d in sc.domain_candidates))

    def test_rejected_site_type_returns_zero_score(self) -> None:
        sc = score_candidate("random app apk", "reject", trend=None, serp=None)
        self.assertEqual(sc.verdict, "reject")
        self.assertEqual(sc.total_score, 0.0)

    def test_kgr_blue_ocean_vs_high_kgr(self) -> None:
        serp_low = _make_serp("css grid generator", ["online_tool"] * 8 + ["guide_wiki"] * 2, kd=18.0, volume=1000)
        serp_low.allintitle_count = 10
        sc_low = score_candidate("css grid generator", "tool", trend=None, serp=serp_low)
        self.assertEqual(sc_low.kgr, 0.01)
        self.assertTrue(any("Blue-ocean KGR (<0.25)" in r for r in sc_low.reasons))

        serp_high = _make_serp("css grid generator", ["online_tool"] * 8 + ["guide_wiki"] * 2, kd=18.0, volume=1000)
        serp_high.allintitle_count = 1500
        sc_high = score_candidate("css grid generator", "tool", trend=None, serp=serp_high)
        self.assertEqual(sc_high.kgr, 1.5)
        self.assertTrue(any("High KGR (>1.0)" in w for w in sc_high.warnings))
        self.assertGreater(sc_low.new_site_friendly, sc_high.new_site_friendly)

    def test_giant_inner_opportunity(self) -> None:
        serp_mega = _make_serp(
            "invoice template maker",
            ["online_tool"] * 6 + ["guide_wiki"] * 4,
            kd=22.0,
            volume=35000,
            domains=["reddit.com", "quora.com", "medium.com", "forbes.com", "niche5.com"],
            homepage_indices=set(),
        )
        sc = score_candidate("invoice template maker", "tool", trend=None, serp=serp_mega)
        self.assertTrue(sc.giant_inner_opportunity)
        self.assertTrue(any("Giant inner-page opportunity" in r for r in sc.reasons))

        # Dedicated homepage present -> giant_inner_opportunity should be False
        serp_blocked = _make_serp(
            "invoice template maker",
            ["online_tool"] * 6 + ["guide_wiki"] * 4,
            kd=22.0,
            volume=35000,
            domains=["reddit.com", "quora.com", "medium.com", "invoicemaker.com", "niche5.com"],
            homepage_indices={3},
        )
        serp_blocked.items[3].is_dedicated_page = True
        sc_blocked = score_candidate("invoice template maker", "tool", trend=None, serp=serp_blocked)
        self.assertFalse(sc_blocked.giant_inner_opportunity)
        self.assertGreater(sc.new_site_friendly, sc_blocked.new_site_friendly)

    def test_trap_flags_zero_click_seasonal_and_low_monetization(self) -> None:
        serp_base = _make_serp("color hex converter", ["online_tool"] * 8 + ["guide_wiki"] * 2, kd=20.0, volume=40000)
        sc_base = score_candidate("color hex converter", "tool", trend=None, serp=serp_base)

        serp_trap = _make_serp("color hex converter", ["online_tool"] * 8 + ["guide_wiki"] * 2, kd=20.0, volume=40000)
        serp_trap.has_answer_box = True
        serp_trap.cpc_usd = 0.0
        serp_trap.allintitle_count = 5
        trend_seasonal = TrendReport(
            keyword="color hex converter",
            recent_7d_slope=-0.1,
            is_new_term=False,
            series_12m=[2, 3, 2, 4, 3, 5, 95, 100, 8, 3, 2, 2],
            provider="serpapi",
        )
        sc_trap = score_candidate("color hex converter", "tool", trend=trend_seasonal, serp=serp_trap)
        self.assertIn("zero_click_trap", sc_trap.trap_flags)
        self.assertIn("seasonal_trap", sc_trap.trap_flags)
        self.assertIn("low_monetization_anomaly", sc_trap.trap_flags)
        self.assertTrue(any("Zero-click trap" in w for w in sc_trap.warnings))
        self.assertTrue(any("Seasonal spike trap" in w for w in sc_trap.warnings))
        self.assertTrue(any("near-zero CPC" in w for w in sc_trap.warnings))
        self.assertAlmostEqual(
            sc_base.score_breakdown["web_intent_fit"] - sc_trap.score_breakdown["web_intent_fit"],
            25.0,
            places=1,
        )
        self.assertAlmostEqual(
            sc_base.score_breakdown["lifespan_expansion"] - sc_trap.score_breakdown["lifespan_expansion"],
            30.0,
            places=1,
        )

    def test_recency_kd_relief(self) -> None:
        serp_50 = _make_serp("flux lora trainer", ["online_tool"] * 8 + ["guide_wiki"] * 2, kd=50.0, volume=20000)
        trend_new = TrendReport(
            keyword="flux lora trainer",
            recent_7d_slope=0.3,
            is_new_term=True,
            age_days=45,
            ratio_vs_gpts=0.6,
            series_12m=[0, 0, 0, 0, 0, 0, 0, 0, 15, 45, 75, 100],
            provider="serpapi",
        )
        sc_new = score_candidate("flux lora trainer", "tool", trend=trend_new, serp=serp_50)
        self.assertTrue(any("New-term recency relief" in r for r in sc_new.reasons))

        trend_old = TrendReport(
            keyword="flux lora trainer",
            recent_7d_slope=0.0,
            is_new_term=False,
            age_days=540,
            series_12m=[50] * 12,
            provider="serpapi",
        )
        sc_old = score_candidate("flux lora trainer", "tool", trend=trend_old, serp=serp_50)
        self.assertGreater(sc_new.new_site_friendly, sc_old.new_site_friendly)

        # Extended 365-day recency window (age_days=300 still gets KD relief)
        trend_300 = TrendReport(
            keyword="flux lora trainer",
            recent_7d_slope=0.1,
            is_new_term=False,
            age_days=300,
            series_12m=[0, 0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100],
            provider="serpapi",
        )
        sc_300 = score_candidate("flux lora trainer", "tool", trend=trend_300, serp=serp_50)
        self.assertTrue(any("New-term recency relief" in r for r in sc_300.reasons))
        self.assertGreater(sc_300.new_site_friendly, sc_old.new_site_friendly)

    def test_short_window_hot_rescues_declining_curve_and_low_vol_new_term_not_rejected(self) -> None:
        serp = _make_serp("slotbound", ["playable_game"] * 8 + ["guide_wiki"] * 2, kd=18.0, volume=None)
        serp.weak_domain_homepages_count = 2
        serp.unmet_intent_gap = True

        trend_cold = TrendReport(
            keyword="slotbound",
            recent_7d_slope=-0.12,
            is_new_term=True,
            age_days=20,
            ratio_vs_gpts=0.1,
            pct_change_7d=-40.0,
            trend_stage="declining",
            short_window_hot=False,
            provider="serpapi",
        )
        trend_hot = TrendReport(
            keyword="slotbound",
            recent_7d_slope=-0.12,
            is_new_term=True,
            age_days=20,
            ratio_vs_gpts=0.1,
            pct_change_7d=-40.0,
            trend_stage="declining",
            short_window_hot=True,
            slope_24h=0.45,
            slope_4h=0.60,
            provider="serpapi",
        )
        sc_cold = score_candidate("slotbound", "game", trend=trend_cold, serp=serp)
        sc_hot = score_candidate("slotbound", "game", trend=trend_hot, serp=serp)
        self.assertGreater(sc_hot.demand_score, sc_cold.demand_score)
        self.assertEqual(sc_hot.gate_results["gate1_timeliness"]["status"], "pass")
        self.assertEqual(sc_hot.strategy_path, "new_term_fast_track")
        self.assertTrue(sc_hot.typo_variants)
        self.assertEqual(len(sc_hot.multilingual_angles), 5)

        # Low-volume new term (demand_score < 30 via unrecorded/tiny gpts ratio & no planner volume) is NEVER rejected
        trend_tiny = TrendReport(
            keyword="brand new puzzle loop",
            recent_7d_slope=-0.10,
            is_new_term=True,
            age_days=14,
            ratio_vs_gpts=0.01,
            estimated_daily_searches=20,
            trend_stage="declining",
            short_window_hot=False,
            provider="serpapi",
        )
        serp_tiny = _make_serp("brand new puzzle loop", ["playable_game"] * 7 + ["guide_wiki"] * 3, kd=15.0, volume=None)
        sc_tiny = score_candidate("brand new puzzle loop", "game", trend=trend_tiny, serp=serp_tiny)
        self.assertNotEqual(sc_tiny.verdict, "reject")
        self.assertEqual(sc_tiny.gate_results["gate2_volume"]["status"], "caution")
        self.assertIn("Low/unrecorded planner volume is normal for new terms", sc_tiny.gate_results["gate2_volume"]["summary"])

        # Confirmed 0 volume on old/evergreen term fails Gate 2
        gates_old_zero, path_old_zero = evaluate_six_gates(
            "dead old keyword",
            "tool",
            freshness="evergreen",
            age_days=700,
            search_volume_us=0,
            demand_score=10.0,
            total_score=45.0,
        )
        self.assertEqual(gates_old_zero["gate2_volume"]["status"], "fail")
        self.assertEqual(path_old_zero, "reject")

    def test_six_gates_board_signals_saturation_intent_gap_and_strategy_paths(self) -> None:
        serp_weak = _make_serp("ai voice cleaner", ["online_tool"] * 7 + ["guide_wiki"] * 3, kd=25.0, volume=15000)
        serp_weak.weak_domain_homepages_count = 2
        serp_weak.unmet_intent_gap = True

        serp_counter = _make_serp("ai voice cleaner", ["online_tool"] * 7 + ["guide_wiki"] * 3, kd=25.0, volume=15000)
        serp_counter.single_domain_plus_mega_inner = True
        serp_counter.domain_saturation_ratio = 0.85

        sc_weak = score_candidate("ai voice cleaner", "tool", trend=None, serp=serp_weak)
        sc_counter = score_candidate("ai voice cleaner", "tool", trend=None, serp=serp_counter)

        self.assertEqual(sc_weak.gate_results["gate3_board"]["status"], "pass")
        self.assertEqual(sc_weak.gate_results["gate4_intent_gap"]["status"], "pass")
        self.assertIn("Weak domain homepages appear in Top 20", sc_weak.gate_results["gate3_board"]["summary"])
        self.assertIn("SERP mixes forums/videos/unrelated pages", sc_weak.gate_results["gate4_intent_gap"]["summary"])
        self.assertGreater(sc_weak.new_site_friendly, sc_counter.new_site_friendly)
        self.assertGreater(sc_weak.score_breakdown["web_intent_fit"], sc_counter.score_breakdown["web_intent_fit"])
        self.assertEqual(sc_counter.gate_results["gate3_board"]["status"], "fail")
        self.assertIn("Counter-example warning", sc_counter.gate_results["gate3_board"]["summary"])
        self.assertIn("Suffix/hyphen/typo domains largely swept", sc_counter.gate_results["gate3_board"]["summary"])

        # Evergreen tool: UX/credits grind without backlink budget vs backlink grind with budget >= 300
        gates_ux, path_ux = evaluate_six_gates(
            "ai background eraser",
            "tool",
            freshness="evergreen",
            age_days=800,
            total_score=76.0,
            demand_score=75.0,
            new_site_friendly=60.0,
            web_intent_fit=85.0,
            monetization=85.0,
            search_volume_us=40000,
            top3_referring_domains_est=400,
            backlink_budget_usd=100.0,
        )
        self.assertEqual(gates_ux["gate1_timeliness"]["status"], "caution")
        self.assertEqual(gates_ux["gate3_board"]["status"], "caution")
        self.assertEqual(path_ux, "evergreen_ux_credits_grind")

        gates_bl, path_bl = evaluate_six_gates(
            "ai background eraser",
            "tool",
            freshness="evergreen",
            age_days=800,
            total_score=78.0,
            demand_score=75.0,
            new_site_friendly=72.0,
            web_intent_fit=85.0,
            monetization=85.0,
            search_volume_us=40000,
            top3_referring_domains_est=350,
            backlink_budget_usd=600.0,
        )
        self.assertEqual(path_bl, "evergreen_backlink_grind")
        self.assertEqual(
            determine_strategy_path(
                site_type="guide",
                gate_results=gates_bl,
                total_score=75.0,
                freshness="evergreen",
                backlink_budget_usd=500.0,
            ),
            "evergreen_backlink_grind",
        )


class TestGeFeiBridge(unittest.TestCase):
    def test_build_brief_overlap_detection_and_export(self) -> None:
        sc = KeywordScore(
            keyword="json diff checker",
            recommended_site_type="tool",
            freshness="evergreen",
            total_score=81.5,
            new_site_friendly=78.0,
            demand_score=84.0,
            monetization_potential=83.0,
            verdict="go_new_site",
            small_expressions=["json diff checker online", "json diff checker free"],
            domain_candidates=["jsondiffchecker.com", "jsondiffchecker.io"],
        )
        serp = _make_serp("json diff checker", ["online_tool"] * 8 + ["guide_wiki"] * 2)
        existing_sites = [
            {
                "name": "JSON Formatter Pro",
                "domain": "jsonformatterpro.com",
                "brief": "Online JSON formatter and diff checker utility",
            }
        ]
        brief = build_site_brief(sc, trend=None, serp=serp, existing_sites=existing_sites)
        self.assertEqual(brief.site_type, "tool")
        self.assertIn("inner_page_first", brief.brief_markdown)
        self.assertIn("jsonformatterpro.com", brief.serp_summary)
        self.assertIn("Differentiate palette", brief.design_direction)

        batches = prepare_domain_batch([sc] * 12, batch_size=2)
        self.assertEqual(batches, [["jsondiffchecker.com", "jsondiffchecker.io"]])

        with tempfile.TemporaryDirectory() as tmp:
            j_path, m_path = export_briefs_json_and_md([brief], Path(tmp))
            self.assertTrue(j_path.exists())
            self.assertTrue(m_path.exists())
            parsed = json.loads(j_path.read_text(encoding="utf-8"))
            self.assertEqual(len(parsed), 1)
            self.assertEqual(parsed[0]["keyword"], "json diff checker")

    def test_build_brief_rejects_rejected_score(self) -> None:
        sc = KeywordScore(
            keyword="bad apk",
            recommended_site_type="reject",
            freshness="unknown",
            total_score=0.0,
            new_site_friendly=0.0,
            demand_score=0.0,
            monetization_potential=0.0,
            verdict="reject",
        )
        with self.assertRaises(ValueError):
            build_site_brief(sc, trend=None, serp=None)

    def test_build_brief_renders_six_gates_strategy_typos_and_multilingual(self) -> None:
        serp = _make_serp("slotbound", ["playable_game"] * 8 + ["guide_wiki"] * 2, kd=16.0, volume=None)
        serp.weak_domain_homepages_count = 1
        serp.unmet_intent_gap = True
        trend = TrendReport(
            keyword="slotbound",
            recent_7d_slope=0.25,
            is_new_term=True,
            age_days=15,
            ratio_vs_gpts=0.65,
            provider="serpapi",
        )
        sc = score_candidate("slotbound", "game", trend=trend, serp=serp)
        brief = build_site_brief(sc, trend=trend, serp=serp)
        self.assertIn("Strategy Path", brief.brief_markdown)
        self.assertIn("new_term_fast_track", brief.brief_markdown)
        self.assertIn("## 6-Gate Judgment Summary", brief.brief_markdown)
        self.assertIn("## Typo & Spacing Backup Variants", brief.brief_markdown)
        self.assertIn("slot bound", brief.brief_markdown)
        self.assertIn("## Multilingual Expansion Angles", brief.brief_markdown)
        self.assertIn("`es`", brief.brief_markdown)


class TestPipelineAndCLI(unittest.TestCase):
    def test_end_to_end_pipeline_with_real_db_and_mocked_collectors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = RadarConfig(
                db_path=tmp_path / "radar.sqlite3",
                seeds_path=SEEDS_PATH,
                output_dir=tmp_path / "output",
                serper_api_key="test-key",
                serpapi_key="test-key",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
            )
            pipeline = KeywordRadarPipeline(config=cfg)

            with (
                patch("keyword_radar.pipeline.SitemapWatcher") as mock_sm_cls,
                patch("keyword_radar.pipeline.TechFeedCollector") as mock_tf_cls,
                patch("keyword_radar.pipeline.TrendsClient") as mock_tr_cls,
                patch("keyword_radar.pipeline.SerpClient") as mock_serp_cls,
                patch("keyword_radar.pipeline.PubSpyWatcher") as mock_ps_cls,
                patch("keyword_radar.pipeline.OpenSourceCollector") as mock_os_cls,
            ):
                mock_sm_cls.return_value.collect.return_value = [
                    RawSignal(keyword="bubble pop puzzle game", source="sitemap_watcher", site_type_hint="game")
                ]
                mock_tf_cls.return_value.collect_all.return_value = [
                    RawSignal(keyword="ai svg icon generator", source="github_trending", site_type_hint="tool")
                ]
                mock_tr_cls.return_value.fetch_rss_trending.return_value = [
                    RawSignal(keyword="elden ring dlc codes", source="trends_rss")
                ]
                mock_ps_cls.return_value.collect.return_value = []
                mock_os_cls.return_value.collect_all.return_value = []

                signals = pipeline.collect(mode="all")
                self.assertGreaterEqual(len(signals), 3)
                # Ensure SitemapWatcher received normalized dict entries with 'url'
                called_sites = mock_sm_cls.return_value.collect.call_args_list[0].args[0]
                self.assertIsInstance(called_sites[0], dict)
                self.assertIn("url", called_sites[0])

                manual_ids = pipeline.add_manual_keywords(["capcut mod apk"], site_type="tool")
                self.assertEqual(len(manual_ids), 1)

                def fake_inspect(kw: str, compare_with_gpts: bool = True) -> TrendReport:
                    return TrendReport(
                        keyword=kw,
                        recent_7d_slope=0.2,
                        is_new_term=("svg" in kw or "bubble" in kw),
                        ratio_vs_gpts=0.65,
                        estimated_daily_searches=3250,
                        series_12m=[0, 0, 0, 0, 0, 0, 10, 25, 50, 75, 90, 100],
                        provider="serpapi",
                    )

                def fake_serp(kw: str, country: str = "US", language: str = "en", use_cache: bool = True, enrich_domain_age: bool = False) -> SerpSnapshot:
                    if "apk" in kw:
                        return _make_serp(kw, ["download_or_app"] * 9 + ["video"])
                    if "svg" in kw:
                        return _make_serp(kw, ["online_tool"] * 8 + ["guide_wiki"] * 2, kd=15.0, young_indices={2})
                    if "bubble" in kw:
                        return _make_serp(kw, ["playable_game"] * 8 + ["video"] * 2, kd=18.0, young_indices={1})
                    return _make_serp(kw, ["guide_wiki"] * 8 + ["video"] * 2, kd=25.0)

                mock_tr_cls.return_value.inspect_keyword.side_effect = fake_inspect
                mock_serp_cls.return_value.search.side_effect = fake_serp
                mock_serp_cls.return_value.fetch_autocomplete.return_value = []

                scores = pipeline.analyze_pending(limit=20, fetch_serp=True, fetch_trends=True)
                self.assertEqual(len(scores), 4)
                verdicts = {s.keyword: s.verdict for s in scores}
                self.assertEqual(verdicts["capcut mod apk"], "reject")
                self.assertEqual(verdicts["ai svg icon generator"], "go_new_site")
                self.assertEqual(verdicts["bubble pop puzzle game"], "go_new_site")

                report = pipeline.export_report(min_score=50.0)
                self.assertGreaterEqual(report["total_candidates"], 2)
                self.assertTrue(Path(report["scorecard_json"]).exists())
                self.assertTrue(Path(report["scorecard_md"]).exists())
                self.assertTrue(Path(report["briefs_json"]).exists())
                self.assertTrue(Path(report["briefs_md"]).exists())
                self.assertTrue(report["domain_batches"])

    def test_cli_offline_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            db_file = tmp_path / "cli_radar.sqlite3"
            out_dir = tmp_path / "cli_out"
            env_file.write_text(
                f"RADAR_DB_PATH={db_file}\n"
                f"RADAR_SEEDS_PATH={SEEDS_PATH}\n"
                f"RADAR_OUTPUT_DIR={out_dir}\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc_add = cli_main(
                    ["--env", str(env_file), "--json", "add", "markdown table generator", "--type", "tool"]
                )
            self.assertEqual(rc_add, 0)
            add_out = json.loads(buf.getvalue())
            self.assertEqual(add_out["added_count"], 1)

            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc_an = cli_main(
                    ["--env", str(env_file), "--json", "analyze", "--type", "tool", "--limit", "10", "--offline"]
                )
            self.assertEqual(rc_an, 0)
            an_out = json.loads(buf2.getvalue())
            self.assertEqual(an_out["analyzed_count"], 1)
            self.assertEqual(an_out["results"][0]["site_type"], "tool")

            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                rc_rep = cli_main(
                    ["--env", str(env_file), "--json", "report", "--type", "tool", "--top", "5"]
                )
            self.assertEqual(rc_rep, 0)
            rep_out = json.loads(buf3.getvalue())
            self.assertEqual(rep_out["total_candidates"], 1)
            self.assertTrue(Path(rep_out["scorecard_md"]).exists())
            self.assertTrue(Path(rep_out["briefs_md"]).exists())

            # Verify DB recorded the candidate cleanly
            with RadarDB(db_file) as db:
                rows = db.list_top_candidates(site_type="tool", limit=5)
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["keyword"], "markdown table generator")

    def test_collect_filters_open_source_collector_by_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = RadarConfig(
                db_path=tmp_path / "radar.sqlite3",
                seeds_path=SEEDS_PATH,
                output_dir=tmp_path / "output",
                serper_api_key="",
                serpapi_key="",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
            )
            pipeline = KeywordRadarPipeline(config=cfg)
            with (
                patch("keyword_radar.pipeline.SitemapWatcher") as mock_sm_cls,
                patch("keyword_radar.pipeline.TechFeedCollector") as mock_tf_cls,
                patch("keyword_radar.pipeline.TrendsClient") as mock_tr_cls,
                patch("keyword_radar.pipeline.PubSpyWatcher") as mock_ps_cls,
                patch("keyword_radar.pipeline.OpenSourceCollector") as mock_os_cls,
            ):
                mock_sm_cls.return_value.collect.return_value = []
                mock_tf_cls.return_value.collect_all.return_value = []
                mock_tr_cls.return_value.fetch_rss_trending.return_value = []
                mock_ps_cls.return_value.collect.return_value = []
                mock_os_cls.return_value.collect_all.return_value = [
                    RawSignal(keyword="steam cozy builder game", source="steam_trending", site_type_hint="game"),
                    RawSignal(keyword="local llm bench tool", source="hn_show", site_type_hint="tool"),
                ]

                game_signals = pipeline.collect(mode="game")
                self.assertEqual([s.keyword for s in game_signals], ["steam cozy builder game"])

    def test_collect_publisher_clusters_and_expand_keyword_matrix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = RadarConfig(
                db_path=tmp_path / "radar.sqlite3",
                seeds_path=SEEDS_PATH,
                output_dir=tmp_path / "output",
                serper_api_key="",
                serpapi_key="",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
            )
            pipeline = KeywordRadarPipeline(config=cfg)

            cluster_signal = RawSignal(
                keyword="sprunki color mixer",
                source="pubspy_publisher_cluster",
                site_type_hint="game",
                source_url="https://sprunkicolormixer.com/",
                raw_meta={
                    "domain": "sprunkicolormixer.com",
                    "registered": "2026-11-20",
                    "traffic_display": "12K",
                    "traffic_num": 12000,
                    "cluster_size": 4,
                    "title": "Sprunki Color Mixer",
                },
            )
            with patch("keyword_radar.pipeline.PubSpyWatcher") as mock_ps_cls:
                mock_ps_cls.return_value.find_prolific_publishers.return_value = [cluster_signal]
                signals = pipeline.collect_publisher_clusters(
                    days_active=90,
                    min_traffic_anchor=5000,
                    recent_days=30,
                    limit=40,
                    probe_top=25,
                    save=True,
                )
                self.assertEqual(len(signals), 1)
                mock_ps_cls.return_value.find_prolific_publishers.assert_called_once_with(
                    days_active=90,
                    min_traffic_anchor=5000,
                    recent_days=30,
                    limit=40,
                    probe_top=25,
                )

            with RadarDB(cfg.db_path) as db:
                saved_kws = db.list_keywords(site_type="game", limit=10)
                self.assertEqual([r["keyword"] for r in saved_kws], ["sprunki color mixer"])

            with patch("keyword_radar.pipeline.SerpClient") as mock_serp_cls:
                mock_serp_cls.return_value.expand_autocomplete_matrix.return_value = {
                    "base": ["svg wave generator online", "svg wave generator free"],
                    "modifiers": {
                        "generator": ["svg wave generator css"],
                    },
                    "unique": [
                        "svg wave generator css",
                        "svg wave generator free",
                        "svg wave generator online",
                    ],
                }
                res_nosave = pipeline.expand_keyword_matrix("svg wave generator", site_type="tool", save=False)
                self.assertEqual(res_nosave["site_type"], "tool")
                self.assertFalse(res_nosave["saved"])
                self.assertEqual(res_nosave["saved_count"], 0)
                self.assertIn("svg wave generator css", res_nosave["small_expressions"])
                self.assertTrue(res_nosave["inner_pages"])

                res_save = pipeline.expand_keyword_matrix("svg wave generator", site_type="tool", save=True)
                self.assertTrue(res_save["saved"])
                self.assertGreater(res_save["saved_count"], 0)

            with RadarDB(cfg.db_path) as db:
                tool_kws = db.list_keywords(site_type="tool", limit=20)
                self.assertTrue(any(r["keyword"] == "svg wave generator css" for r in tool_kws))

    def test_cli_publishers_and_expand_subcommands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            db_file = tmp_path / "cli_radar.sqlite3"
            out_dir = tmp_path / "cli_out"
            env_file.write_text(
                f"RADAR_DB_PATH={db_file}\n"
                f"RADAR_SEEDS_PATH={SEEDS_PATH}\n"
                f"RADAR_OUTPUT_DIR={out_dir}\n",
                encoding="utf-8",
            )

            cluster_signal = RawSignal(
                keyword="pixel dungeon codes",
                source="pubspy_publisher_cluster",
                site_type_hint="guide",
                raw_meta={
                    "domain": "pixeldungeoncodes.com",
                    "registered": "2026-11-22",
                    "traffic_display": "8K",
                    "traffic_num": 8000,
                    "cluster_size": 3,
                    "title": "Pixel Dungeon Codes",
                },
            )

            buf_pub = io.StringIO()
            with (
                patch("keyword_radar.pipeline.PubSpyWatcher") as mock_ps_cls,
                redirect_stdout(buf_pub),
            ):
                mock_ps_cls.return_value.find_prolific_publishers.return_value = [cluster_signal]
                rc_pub = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--json",
                        "publishers",
                        "--days-active",
                        "90",
                        "--min-traffic",
                        "5000",
                        "--recent-days",
                        "30",
                        "--limit",
                        "40",
                        "--probe-top",
                        "25",
                        "--no-save",
                    ]
                )
            self.assertEqual(rc_pub, 0)
            pub_out = json.loads(buf_pub.getvalue())
            self.assertEqual(pub_out["command"], "publishers")
            self.assertEqual(pub_out["collected_count"], 1)
            self.assertFalse(pub_out["saved"])
            self.assertEqual(pub_out["items"][0]["domain"], "pixeldungeoncodes.com")

            buf_exp = io.StringIO()
            with (
                patch("keyword_radar.pipeline.SerpClient") as mock_serp_cls,
                redirect_stdout(buf_exp),
            ):
                mock_serp_cls.return_value.expand_autocomplete_matrix.return_value = {
                    "base": ["json diff checker online"],
                    "modifiers": {"free": ["json diff checker free"]},
                    "unique": ["json diff checker free", "json diff checker online"],
                }
                rc_exp = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--json",
                        "expand",
                        "json diff checker",
                        "--type",
                        "tool",
                        "--save",
                    ]
                )
            self.assertEqual(rc_exp, 0)
            exp_out = json.loads(buf_exp.getvalue())
            self.assertEqual(exp_out["command"], "expand")
            self.assertEqual(exp_out["site_type"], "tool")
            self.assertTrue(exp_out["saved"])
            self.assertGreater(exp_out["saved_count"], 0)
            self.assertIn("json diff checker free", exp_out["small_expressions"])

    def test_weighted_formula_decouples_gefei_support_from_build_priority(self) -> None:
        from keyword_radar.analyzers import FORMULA_WEIGHTS, assess_delivery_cost, evaluate_with_formula

        self.assertAlmostEqual(sum(FORMULA_WEIGHTS.values()), 1.0, places=6)

        # Even if GeFeiSites does NOT support video upload/GPU natively (`external_custom`),
        # strong demand, open board, monetization, and delivery cost overrides still drive high score cleanly.
        sc = evaluate_with_formula(
            "ai video watermark remover",
            "tool",
            demand_trend=90.0,
            competition_friendly=72.0,
            timeliness=80.0,
            delivery_cost=75.0,
            web_intent_fit=88.0,
            monetization=85.0,
            compliance_safety=70.0,
        )
        expected = round(
            0.25 * 90 + 0.30 * 72 + 0.10 * 80 + 0.15 * 75 + 0.10 * 85 + 0.05 * 88 + 0.05 * 70,
            1,
        )
        self.assertEqual(sc.total_score, expected)
        self.assertEqual(sc.priority_tier, "A")
        self.assertEqual(sc.verdict, "go_new_site")
        self.assertEqual(sc.build_stack, "external_custom")

        # Auto delivery_cost penalizes GPU video processing (~30) vs pure formula calculator (~95)
        sc_auto = evaluate_with_formula(
            "ai video watermark remover",
            "tool",
            demand_trend=90.0,
            competition_friendly=72.0,
            timeliness=80.0,
            web_intent_fit=88.0,
            monetization=85.0,
            compliance_safety=70.0,
        )
        self.assertEqual(sc_auto.delivery_cost_score, 30.0)
        calc_cost, _ = assess_delivery_cost("fers annuity calculator", "tool")
        self.assertEqual(calc_cost, 95.0)

        brief = build_site_brief(sc, trend=None, serp=None)
        self.assertEqual(brief.build_stack, "external_custom")
        self.assertIn("external_custom", brief.brief_markdown)

    def test_cli_formula_batch_and_single(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            env_file.write_text(
                f"RADAR_DB_PATH={tmp_path / 'radar.sqlite3'}\nRADAR_OUTPUT_DIR={tmp_path / 'out'}\n",
                encoding="utf-8",
            )
            batch_file = tmp_path / "batch.json"
            batch_file.write_text(
                json.dumps(
                    [
                        {
                            "keyword": "skp to kmz converter",
                            "site_type": "tool",
                            "demand_trend": 68,
                            "competition_friendly": 88,
                            "timeliness": 80,
                            "web_intent_fit": 92,
                            "monetization": 78,
                            "compliance_safety": 90,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--seeds",
                        str(SEEDS_PATH),
                        "formula",
                        "--batch-json",
                        str(batch_file),
                        "--save",
                        "--json",
                    ]
                )
            self.assertEqual(rc, 0)
            out = json.loads(buf.getvalue())
            self.assertEqual(out["command"], "formula")
            self.assertEqual(out["evaluated_count"], 1)
            self.assertTrue(out["saved"])
            # 3D .skp binary parsing delivery_cost auto-penalizes S -> A
            self.assertEqual(out["items"][0]["delivery_cost_score"], 35.0)
            self.assertEqual(out["items"][0]["priority_tier"], "A")
            self.assertEqual(out["items"][0]["verdict"], "go_new_site")
            self.assertEqual(out["items"][0]["build_stack"], "gefei_partial")

    def test_90d_lifecycle_and_dedicated_vs_inner_counts_in_scorer(self) -> None:
        from keyword_radar.analyzers import evaluate_with_formula

        trend = TrendReport(
            keyword="mandy gta6",
            recent_7d_slope=0.30,
            is_new_term=True,
            ratio_vs_gpts=4.05,
            estimated_daily_searches=20250,
            first_seen_date="2026-11-18",
            age_days=9,
            breakout_date="2026-11-19",
            started_from_zero_7d=True,
            trend_stage="rising",
            provider="serpapi",
        )
        serp = _make_serp("mandy gta6", ["guide_wiki"] * 9 + ["video"], kd=18.0)
        serp.dedicated_pages_count = 9
        serp.inner_candidates_count = 80
        sc = score_candidate("mandy gta6", "guide", trend=trend, serp=serp)
        self.assertEqual(sc.landing_recommendation, "new_site_homepage")
        self.assertIn("出现于 2026-11-18", sc.recommendation_summary)
        self.assertIn("爆发于 2026-11-19", sc.recommendation_summary)
        self.assertIn("GPTs×4.05", sc.recommendation_summary)
        self.assertIn("上升中", sc.recommendation_summary)

        sc_f = evaluate_with_formula(
            "mandy gta6",
            "guide",
            demand_trend=95,
            competition_friendly=88,
            web_intent_fit=90,
            monetization=70,
            lifespan_expansion=80,
            compliance_safety=60,
            freshness="new",
            can_rebrand_domain=True,
            first_seen_date="2026-11-18",
            breakout_date="2026-11-19",
            ratio_vs_gpts=4.05,
            trend_stage="rising",
            dedicated_pages=9,
            inner_candidates=80,
        )
        self.assertEqual(sc_f.landing_recommendation, "new_site_homepage")
        self.assertIn("专门页 9 / 内页候选 80", sc_f.recommendation_summary)

    def test_pipeline_expand_roots_and_cli_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            db_file = tmp_path / "roots.sqlite3"
            out_dir = tmp_path / "out"
            env_file.write_text(
                f"RADAR_DB_PATH={db_file}\n"
                f"RADAR_SEEDS_PATH={SEEDS_PATH}\n"
                f"RADAR_OUTPUT_DIR={out_dir}\n",
                encoding="utf-8",
            )
            cfg = RadarConfig(
                db_path=db_file,
                seeds_path=SEEDS_PATH,
                output_dir=out_dir,
                serper_api_key="",
                serpapi_key="",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
            )
            pipeline = KeywordRadarPipeline(config=cfg)

            with (
                patch("keyword_radar.pipeline.SerpClient") as mock_serp_cls,
                patch("keyword_radar.pipeline.TrendsClient") as mock_tr_cls,
            ):
                mock_serp_cls.return_value.expand_autocomplete_matrix.side_effect = (
                    lambda root, **kw: {
                        "base": [f"ai {root} free", f"online {root}"],
                        "modifiers": {"free": [f"ai {root} free"]},
                        "youtube": [f"{root} tutorial tool"],
                        "unique": [f"ai {root} free", f"online {root}", f"{root} tutorial tool"],
                    }
                )
                mock_tr_cls.return_value.scan_roots_rising.return_value = [
                    RawSignal(keyword="svg path generator", source="trends_rising", site_type_hint="tool")
                ]

                res = pipeline.expand_roots(
                    roots=None,
                    max_roots=2,
                    site_type="tool",
                    include_youtube=True,
                    include_rising_trends=True,
                    save=True,
                )
                self.assertEqual(res["roots"], ["generator", "maker"])
                self.assertIn("svg path generator", res["keywords"])
                self.assertEqual(res["rising_count"], 1)
                self.assertTrue(res["saved"])
                self.assertGreater(res["saved_count"], 0)

            buf = io.StringIO()
            with (
                patch("keyword_radar.pipeline.SerpClient") as mock_serp_cls,
                patch("keyword_radar.pipeline.TrendsClient") as mock_tr_cls,
                redirect_stdout(buf),
            ):
                mock_serp_cls.return_value.expand_autocomplete_matrix.return_value = {
                    "base": ["json checker online"],
                    "unique": ["json checker online"],
                }
                mock_tr_cls.return_value.scan_roots_rising.return_value = []
                rc = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--json",
                        "roots",
                        "--roots",
                        "checker",
                        "--limit-roots",
                        "1",
                        "--no-youtube",
                        "--rising-trends",
                        "--save",
                    ]
                )
            self.assertEqual(rc, 0)
            cli_out = json.loads(buf.getvalue())
            self.assertEqual(cli_out["command"], "roots")
            self.assertFalse(cli_out["include_youtube"])
            self.assertIn("json checker online", cli_out["keywords"])

    def test_pipeline_run_combo_loop_and_cli_combo_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            db_file = tmp_path / "combo.sqlite3"
            out_dir = tmp_path / "out"
            env_file.write_text(
                f"RADAR_DB_PATH={db_file}\n"
                f"RADAR_SEEDS_PATH={SEEDS_PATH}\n"
                f"RADAR_OUTPUT_DIR={out_dir}\n",
                encoding="utf-8",
            )
            cfg = RadarConfig(
                db_path=db_file,
                seeds_path=SEEDS_PATH,
                output_dir=out_dir,
                serper_api_key="",
                serpapi_key="",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
            )

            with RadarDB(db_file) as db:
                db.save_serp(
                    _make_serp(
                        "svg blob maker",
                        ["online_tool"] * 6,
                        domains=["blobmaker.app", "haikei.app", "reddit.com"],
                    )
                )

            pipeline = KeywordRadarPipeline(config=cfg)
            with patch("keyword_radar.pipeline.ComboLoopCollector") as mock_combo_cls:
                mock_combo_cls.return_value.extract_peer_domains.return_value = ["blobmaker.app", "haikei.app"]
                mock_combo_cls.return_value.collect_from_domains.return_value = [
                    RawSignal(keyword="svg wave divider", source="combo_loop", site_type_hint="tool")
                ]

                res = pipeline.run_combo_loop(
                    keywords=["svg blob maker"],
                    max_urls_per_site=15,
                    save=True,
                )
                self.assertEqual(res["snapshots_used"], 1)
                self.assertEqual(res["peer_domains"], ["blobmaker.app", "haikei.app"])
                self.assertEqual(res["collected_count"], 1)
                self.assertEqual(res["saved_count"], 1)

            buf = io.StringIO()
            with (
                patch("keyword_radar.pipeline.ComboLoopCollector") as mock_combo_cls,
                redirect_stdout(buf),
            ):
                mock_combo_cls.return_value.extract_peer_domains.return_value = ["blobmaker.app"]
                mock_combo_cls.return_value.collect_from_domains.return_value = [
                    RawSignal(keyword="mesh gradient generator", source="combo_loop", site_type_hint="tool")
                ]
                rc = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--json",
                        "combo-loop",
                        "--keywords",
                        "svg blob maker",
                        "--max-urls",
                        "10",
                        "--no-save",
                    ]
                )
            self.assertEqual(rc, 0)
            cli_out = json.loads(buf.getvalue())
            self.assertEqual(cli_out["command"], "combo-loop")
            self.assertFalse(cli_out["saved"])
            self.assertEqual(cli_out["saved_count"], 0)
            self.assertEqual(cli_out["sample_keywords"], ["mesh gradient generator"])

    def test_pipeline_import_csv_scorecard_and_cli_import_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            db_file = tmp_path / "csv.sqlite3"
            out_dir = tmp_path / "out"
            csv_file = tmp_path / "semrush.csv"
            csv_file.write_text("Keyword,Volume,KD,CPC\nqr code generator,45000,15,1.20\n", encoding="utf-8")
            env_file.write_text(
                f"RADAR_DB_PATH={db_file}\n"
                f"RADAR_SEEDS_PATH={SEEDS_PATH}\n"
                f"RADAR_OUTPUT_DIR={out_dir}\n",
                encoding="utf-8",
            )
            cfg = RadarConfig(
                db_path=db_file,
                seeds_path=SEEDS_PATH,
                output_dir=out_dir,
                serper_api_key="",
                serpapi_key="",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
            )

            pre_serp = _make_serp(
                "qr code generator",
                ["online_tool"] * 8 + ["guide_wiki"] * 2,
                kd=15.0,
                volume=45000,
                domains=["reddit.com", "quora.com", "medium.com", "niche4.com", "niche5.com"],
            )
            pre_serp.allintitle_count = 90
            pre_serp.cpc_usd = 1.20

            pipeline = KeywordRadarPipeline(config=cfg)
            with patch("keyword_radar.pipeline.CsvKeywordImporter") as mock_csv_cls:
                mock_csv_cls.return_value.import_file.return_value = [
                    (
                        RawSignal(keyword="qr code generator", source="csv_import", site_type_hint="tool"),
                        pre_serp,
                    )
                ]
                res = pipeline.import_csv(
                    csv_file,
                    site_type="tool",
                    min_volume=1000,
                    max_kd=30.0,
                    min_cpc=0.5,
                    exclude_navigational=True,
                    run_analyze=True,
                )
                self.assertEqual(res["imported_count"], 1)
                self.assertEqual(res["serp_saved_count"], 1)
                self.assertEqual(res["analyzed_count"], 1)

            report = pipeline.export_report(site_type="tool", top_n=5)
            scorecard_md = Path(report["scorecard_md"]).read_text(encoding="utf-8")
            self.assertIn("| KGR | Flags |", scorecard_md)
            self.assertIn("0.002", scorecard_md)
            self.assertIn("giant-inner", scorecard_md)

            buf = io.StringIO()
            with (
                patch("keyword_radar.pipeline.CsvKeywordImporter") as mock_csv_cls,
                redirect_stdout(buf),
            ):
                mock_csv_cls.return_value.import_file.return_value = [
                    (
                        RawSignal(keyword="markdown pdf converter", source="csv_import", site_type_hint="tool"),
                        None,
                    )
                ]
                rc = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--json",
                        "import-csv",
                        str(csv_file),
                        "--type",
                        "tool",
                        "--min-volume",
                        "500",
                        "--max-kd",
                        "40",
                        "--min-cpc",
                        "0.1",
                        "--keep-nav",
                        "--analyze",
                    ]
                )
            self.assertEqual(rc, 0)
            cli_out = json.loads(buf.getvalue())
            self.assertEqual(cli_out["command"], "import-csv")
            self.assertEqual(cli_out["imported_count"], 1)
            self.assertEqual(cli_out["analyzed_count"], 1)

    def test_pipeline_check_domain_saturation_and_cli_domain_saturation_and_formula_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            db_file = tmp_path / "sat.sqlite3"
            out_dir = tmp_path / "out"
            env_file.write_text(
                f"RADAR_DB_PATH={db_file}\n"
                f"RADAR_SEEDS_PATH={SEEDS_PATH}\n"
                f"RADAR_OUTPUT_DIR={out_dir}\n",
                encoding="utf-8",
            )
            cfg = RadarConfig(
                db_path=db_file,
                seeds_path=SEEDS_PATH,
                output_dir=out_dir,
                serper_api_key="",
                serpapi_key="",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
            )
            pipeline = KeywordRadarPipeline(config=cfg)

            mock_rdap_payload = {
                "checked": 5,
                "taken": 4,
                "available": 1,
                "saturation_ratio": 0.8,
                "taken_domains": ["slotbound.com", "slotboundgame.com", "playslotbound.com", "slot-bound.com"],
                "available_domains": ["slotbound.io"],
            }
            with patch("keyword_radar.pipeline.RdapClient") as mock_rdap_cls:
                mock_rdap_cls.return_value.check_domain_saturation.return_value = mock_rdap_payload
                sat = pipeline.check_domain_saturation("slotbound", site_type="game")
                self.assertEqual(sat["keyword"], "slotbound")
                self.assertEqual(sat["saturation_ratio"], 0.8)
                self.assertTrue(sat["saturation_warning"])
                self.assertTrue(any("slotbound" in d for d in sat["domains_checked"]))
                self.assertTrue(any("slot-bound" in d for d in sat["domains_checked"]))
                self.assertTrue(mock_rdap_cls.return_value.check_domain_saturation.called)

            buf_ds = io.StringIO()
            with (
                patch("keyword_radar.pipeline.RdapClient") as mock_rdap_cls,
                redirect_stdout(buf_ds),
            ):
                mock_rdap_cls.return_value.check_domain_saturation.return_value = mock_rdap_payload
                rc_ds = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--json",
                        "domain-saturation",
                        "slotbound",
                        "--type",
                        "game",
                    ]
                )
            self.assertEqual(rc_ds, 0)
            ds_out = json.loads(buf_ds.getvalue())
            self.assertEqual(ds_out["command"], "domain-saturation")
            self.assertEqual(ds_out["saturation_ratio"], 0.8)
            self.assertTrue(ds_out["saturation_warning"])

            buf_fm = io.StringIO()
            with redirect_stdout(buf_fm):
                rc_fm = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--json",
                        "formula",
                        "slotbound",
                        "--type",
                        "game",
                        "--demand",
                        "78",
                        "--competition",
                        "82",
                        "--intent",
                        "85",
                        "--monetize",
                        "72",
                        "--lifespan",
                        "75",
                        "--safety",
                        "90",
                        "--stage",
                        "declining",
                        "--short-hot",
                        "--weak-homepages",
                        "2",
                        "--unmet-gap",
                        "--saturation",
                        "0.35",
                        "--rd-est",
                        "40",
                        "--dev-hours",
                        "12",
                        "--backlink-budget",
                        "200",
                        "--save",
                    ]
                )
            self.assertEqual(rc_fm, 0)
            fm_out = json.loads(buf_fm.getvalue())
            item = fm_out["items"][0]
            self.assertEqual(item["strategy_path"], "new_term_fast_track")
            self.assertEqual(item["gate_results"]["gate1_timeliness"]["status"], "pass")
            self.assertEqual(item["gate_results"]["gate3_board"]["status"], "pass")
            self.assertEqual(item["gate_results"]["gate4_intent_gap"]["status"], "pass")
            self.assertTrue(item["typo_variants"])
            self.assertEqual(len(item["multilingual_angles"]), 5)

            # Verify DB persistence & scorecard export preserve new fields
            report = pipeline.export_report(site_type="game", top_n=5)
            scorecard_md = Path(report["scorecard_md"]).read_text(encoding="utf-8")
            self.assertIn("new_term_fast_track", scorecard_md)
            self.assertIn("Typo & Multilingual Backup Summary", scorecard_md)
            briefs_md = Path(report["briefs_md"]).read_text(encoding="utf-8")
            self.assertIn("## 6-Gate Judgment Summary", briefs_md)

    def test_pipeline_verify_google_ads_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = RadarConfig(
                db_path=tmp_path / "ads_verify.sqlite3",
                seeds_path=SEEDS_PATH,
                output_dir=tmp_path / "out",
                serper_api_key="",
                serpapi_key="",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
                google_ads_client_id="cid-secret",
                google_ads_client_secret="csec-secret",
                google_ads_refresh_token="rtok-secret",
                google_ads_customer_id="1234567890",
                google_ads_developer_token="dev-secret",
            )
            pipeline = KeywordRadarPipeline(config=cfg)

            # 1. Missing config -> clean error, no secrets leaked
            with patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls:
                mock_client = mock_ads_cls.from_config.return_value
                mock_client.is_configured.return_value = False
                res_missing = pipeline.verify_google_ads()
                self.assertFalse(res_missing["ok"])
                self.assertFalse(res_missing["configured"])
                self.assertIn("Google Ads credentials missing", res_missing["error"])
                self.assertNotIn("csec-secret", json.dumps(res_missing))
                self.assertNotIn("rtok-secret", json.dumps(res_missing))

            # 2. invalid_grant -> structured diagnostic JSON
            with patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls:
                mock_client = mock_ads_cls.from_config.return_value
                mock_client.is_configured.return_value = True
                mock_client.verify_readonly.side_effect = GoogleAdsAuthError(
                    "invalid_grant",
                    "OAuth refresh_token is invalid or expired (invalid_grant); please re-authorize.",
                )
                res_auth = pipeline.verify_google_ads()
                self.assertFalse(res_auth["ok"])
                self.assertEqual(res_auth["error_code"], "invalid_grant")
                self.assertIn("expired", res_auth["detail"])

            # 3. 403 error & multiple customer selection error
            with patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls:
                mock_client = mock_ads_cls.from_config.return_value
                mock_client.is_configured.return_value = True
                mock_client.verify_readonly.side_effect = GoogleAdsApiError(
                    403,
                    "PERMISSION_DENIED",
                    "PERMISSION_DENIED",
                    "The caller does not have permission",
                )
                res_403 = pipeline.verify_google_ads()
                self.assertFalse(res_403["ok"])
                self.assertEqual(res_403["status_code"], 403)
                self.assertEqual(res_403["error_code"], "PERMISSION_DENIED")
                self.assertIn("permission", res_403["detail"])

                mock_client.verify_readonly.side_effect = GoogleAdsCustomerError(
                    ["1111111111", "2222222222"],
                    "Multiple accessible Google Ads customers found",
                )
                res_multi = pipeline.verify_google_ads()
                self.assertFalse(res_multi["ok"])
                self.assertEqual(res_multi["error_code"], "multiple_customers")
                self.assertEqual(res_multi["customers"], ["1111111111", "2222222222"])

            # 4. Successful 14800 / 720 verification
            with patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls:
                mock_client = mock_ads_cls.from_config.return_value
                mock_client.is_configured.return_value = True
                mock_client.verify_readonly.return_value = {
                    "ok": True,
                    "customer_id": "1234567890",
                    "sample_results": [
                        {"text": "fers annuity calculator", "avg_monthly_searches": 14800},
                        {"text": "string art generator", "avg_monthly_searches": 720},
                    ],
                }
                res_ok = pipeline.verify_google_ads(
                    keywords=["fers annuity calculator", "string art generator"]
                )
                self.assertTrue(res_ok["ok"])
                self.assertTrue(res_ok["configured"])
                self.assertEqual(res_ok["sample_results"][0]["avg_monthly_searches"], 14800)
                self.assertEqual(res_ok["sample_results"][1]["avg_monthly_searches"], 720)
                mock_client.verify_readonly.assert_called_once_with(
                    sample_keywords=["fers annuity calculator", "string art generator"]
                )

    def test_pipeline_enrich_google_ads_volumes_and_analyze_merge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_file = tmp_path / "ads_enrich.sqlite3"
            out_dir = tmp_path / "out"
            cfg = RadarConfig(
                db_path=db_file,
                seeds_path=SEEDS_PATH,
                output_dir=out_dir,
                serper_api_key="test-key",
                serpapi_key="",
                dataforseo_login="",
                dataforseo_password="",
                http_timeout=5,
                google_ads_client_id="cid",
                google_ads_client_secret="csec",
                google_ads_refresh_token="rtok",
                google_ads_customer_id="1234567890",
                google_ads_developer_token="dev",
            )
            pipeline = KeywordRadarPipeline(config=cfg)

            # Seed existing cached SERP with organic items & search_volume_us=None
            existing_serp = _make_serp(
                "fers annuity calculator",
                ["online_tool"] * 8 + ["guide_wiki"] * 2,
                provider="serper",
                kd=19.0,
                volume=None,
                young_indices={2},
            )
            with RadarDB(db_file) as db:
                db.upsert_signal(
                    RawSignal(
                        keyword="fers annuity calculator",
                        source="manual",
                        site_type_hint="tool",
                    )
                )
                db.upsert_signal(
                    RawSignal(
                        keyword="zero volume niche tool",
                        source="manual",
                        site_type_hint="tool",
                    )
                )
                db.upsert_signal(
                    RawSignal(
                        keyword="unrecorded new tool",
                        source="manual",
                        site_type_hint="tool",
                    )
                )
                db.save_serp(existing_serp)

            sample_monthly = [
                {"year": 2026, "month": "OCTOBER", "monthly_searches": 14800},
                {"year": 2026, "month": "NOVEMBER", "monthly_searches": 14800},
            ]
            ads_response = {
                "results": [
                    {
                        "text": "fers annuity calculator",
                        "close_variants": ["fers retirement annuity calculator"],
                        "avg_monthly_searches": 14800,
                        "monthly_search_volumes": sample_monthly,
                    },
                    {
                        "text": "zero volume niche tool",
                        "close_variants": [],
                        "avg_monthly_searches": 0,
                        "monthly_search_volumes": [
                            {"year": 2026, "month": "NOVEMBER", "monthly_searches": 0}
                        ],
                    },
                    {
                        "text": "unrecorded new tool",
                        "close_variants": [],
                        "avg_monthly_searches": None,
                        "monthly_search_volumes": [],
                    },
                ]
            }

            with patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls:
                mock_client = mock_ads_cls.from_config.return_value
                mock_client.is_configured.return_value = True
                mock_client.fetch_historical_metrics.return_value = ads_response
                mock_client.to_serp_snapshot.side_effect = lambda kw, row: SerpSnapshot(
                    keyword=kw,
                    search_volume_us=row["avg_monthly_searches"],
                    provider="google_ads",
                    close_variants=list(row["close_variants"]),
                    monthly_search_volumes=list(row["monthly_search_volumes"]),
                )
                mock_client.to_trend_report.side_effect = lambda kw, row: TrendReport(
                    keyword=kw,
                    estimated_daily_searches=(
                        round(row["avg_monthly_searches"] / 30)
                        if row["avg_monthly_searches"] is not None
                        else None
                    ),
                    provider="google_ads",
                )

                res = pipeline.enrich_google_ads_volumes(site_type="tool", limit=10, save=True)
                self.assertTrue(res["ok"])
                self.assertEqual(res["matched_count"], 3)
                self.assertEqual(res["saved_count"], 3)

                by_text = {item["text"]: item for item in res["items"]}
                self.assertEqual(by_text["fers annuity calculator"]["avg_monthly_searches"], 14800)
                self.assertTrue(by_text["fers annuity calculator"]["merged_existing_serp"])
                self.assertEqual(by_text["fers annuity calculator"]["monthly_search_volumes_count"], 2)
                self.assertEqual(by_text["zero volume niche tool"]["avg_monthly_searches"], 0)
                self.assertIsNone(by_text["unrecorded new tool"]["avg_monthly_searches"])

            # Verify DB preserved organic SERP items and exact 0 vs None volumes
            with RadarDB(db_file) as db:
                cached_fers = db.get_cached_serp("fers annuity calculator", max_age_hours=24 * 365)
                self.assertIsNotNone(cached_fers)
                assert cached_fers is not None
                self.assertEqual(len(cached_fers.items), 10)
                self.assertEqual(cached_fers.provider, "serper")
                self.assertEqual(cached_fers.keyword_difficulty, 19.0)
                self.assertEqual(cached_fers.search_volume_us, 14800)
                self.assertEqual(cached_fers.close_variants, ["fers retirement annuity calculator"])
                self.assertEqual(len(cached_fers.monthly_search_volumes), 2)

                cached_zero = db.get_cached_serp("zero volume niche tool", max_age_hours=24 * 365)
                self.assertIsNotNone(cached_zero)
                assert cached_zero is not None
                self.assertEqual(cached_zero.search_volume_us, 0)

                cached_none = db.get_cached_serp("unrecorded new tool", max_age_hours=24 * 365)
                self.assertIsNotNone(cached_none)
                assert cached_none is not None
                self.assertIsNone(cached_none.search_volume_us)

                trend_fers = db.get_latest_trend("fers annuity calculator")
                self.assertIsNotNone(trend_fers)
                assert trend_fers is not None
                self.assertEqual(trend_fers.provider, "google_ads")

            # Also verify analyze_pending batch-merges Google Ads volume and survives Google Ads failure
            pipeline.add_manual_keywords(["string art generator"], site_type="tool")
            with (
                patch("keyword_radar.pipeline.SerpClient") as mock_serp_cls,
                patch("keyword_radar.pipeline.TrendsClient") as mock_tr_cls,
                patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls,
            ):
                mock_tr_cls.return_value.inspect_keyword.side_effect = lambda kw, compare_with_gpts=True: TrendReport(
                    keyword=kw, provider="serpapi"
                )
                mock_serp_cls.return_value.search.side_effect = lambda kw, **kwargs: _make_serp(
                    kw, ["online_tool"] * 8 + ["guide_wiki"] * 2, kd=16.0, volume=None
                )
                mock_serp_cls.return_value.fetch_autocomplete.return_value = []
                mock_ads_client = mock_ads_cls.from_config.return_value
                mock_ads_client.is_configured.return_value = True
                mock_ads_client.fetch_historical_metrics.return_value = {
                    "results": [
                        {
                            "text": "string art generator",
                            "close_variants": [],
                            "avg_monthly_searches": 720,
                            "monthly_search_volumes": [],
                        }
                    ]
                }
                mock_ads_client.to_serp_snapshot.side_effect = lambda kw, row: SerpSnapshot(
                    keyword=kw,
                    search_volume_us=row["avg_monthly_searches"],
                    provider="google_ads",
                )

                scores = pipeline.analyze_pending(site_type="tool", limit=10, fetch_serp=True, fetch_trends=True)
                self.assertTrue(any(s.keyword == "string art generator" for s in scores))

            with RadarDB(db_file) as db:
                cached_str = db.get_cached_serp("string art generator", max_age_hours=24 * 365)
                self.assertIsNotNone(cached_str)
                assert cached_str is not None
                self.assertEqual(cached_str.search_volume_us, 720)
                self.assertEqual(len(cached_str.items), 10)

            report = pipeline.export_report(site_type="tool", top_n=10)
            by_cand_kw = {c["keyword"]: c for c in report["candidates"]}
            self.assertEqual(by_cand_kw["string art generator"]["avg_monthly_searches"], 720)
            self.assertEqual(by_cand_kw["zero volume niche tool"]["avg_monthly_searches"], 0)
            scorecard_md = Path(report["scorecard_md"]).read_text(encoding="utf-8")
            self.assertIn("| Vol/mo |", scorecard_md)
            self.assertIn("| 720 |", scorecard_md)

            # Error resilience in analyze_pending when Google Ads throws
            pipeline.add_manual_keywords(["svg badge maker"], site_type="tool")
            with (
                patch("keyword_radar.pipeline.SerpClient") as mock_serp_cls,
                patch("keyword_radar.pipeline.TrendsClient") as mock_tr_cls,
                patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls,
            ):
                mock_tr_cls.return_value.inspect_keyword.side_effect = lambda kw, compare_with_gpts=True: TrendReport(
                    keyword=kw, provider="serpapi"
                )
                mock_serp_cls.return_value.search.side_effect = lambda kw, **kwargs: _make_serp(
                    kw, ["online_tool"] * 8 + ["guide_wiki"] * 2, kd=16.0, volume=None
                )
                mock_serp_cls.return_value.fetch_autocomplete.return_value = []
                mock_ads_client = mock_ads_cls.from_config.return_value
                mock_ads_client.is_configured.return_value = True
                mock_ads_client.fetch_historical_metrics.side_effect = GoogleAdsApiError(
                    503, "UNAVAILABLE", "UNAVAILABLE", "Service unavailable"
                )

                scores_resilient = pipeline.analyze_pending(
                    site_type="tool", limit=10, fetch_serp=True, fetch_trends=True
                )
                self.assertEqual([s.keyword for s in scores_resilient], ["svg badge maker"])

    def test_cli_ads_verify_and_ads_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_file = tmp_path / ".env"
            db_file = tmp_path / "cli_ads.sqlite3"
            out_dir = tmp_path / "out"
            env_file.write_text(
                f"RADAR_DB_PATH={db_file}\n"
                f"RADAR_SEEDS_PATH={SEEDS_PATH}\n"
                f"RADAR_OUTPUT_DIR={out_dir}\n",
                encoding="utf-8",
            )

            # 1. ads-verify returns exit code 1 when unconfigured / ok=False
            buf_fail = io.StringIO()
            with (
                patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls,
                redirect_stdout(buf_fail),
            ):
                mock_ads_cls.from_config.return_value.is_configured.return_value = False
                rc_fail = cli_main(["--env", str(env_file), "--json", "ads-verify"])
            self.assertEqual(rc_fail, 1)
            fail_out = json.loads(buf_fail.getvalue())
            self.assertEqual(fail_out["command"], "ads-verify")
            self.assertFalse(fail_out["ok"])
            self.assertFalse(fail_out["configured"])

            # 2. ads-verify returns exit code 0 when ok=True and uses default sample keywords
            buf_ok = io.StringIO()
            with (
                patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls,
                redirect_stdout(buf_ok),
            ):
                mock_client = mock_ads_cls.from_config.return_value
                mock_client.is_configured.return_value = True
                mock_client.verify_readonly.return_value = {
                    "ok": True,
                    "customer_id": "1234567890",
                    "results": [
                        {"text": "fers annuity calculator", "avg_monthly_searches": 14800},
                        {"text": "string art generator", "avg_monthly_searches": 720},
                    ],
                }
                rc_ok = cli_main(["--env", str(env_file), "--json", "ads-verify"])
            self.assertEqual(rc_ok, 0)
            ok_out = json.loads(buf_ok.getvalue())
            self.assertEqual(ok_out["command"], "ads-verify")
            self.assertTrue(ok_out["ok"])
            mock_client.verify_readonly.assert_called_once_with(
                sample_keywords=["fers annuity calculator", "string art generator"]
            )

            # 3. ads-metrics with --keywords and --no-save preserves null / 0 / int
            buf_metrics = io.StringIO()
            with (
                patch("keyword_radar.pipeline.GoogleAdsClient") as mock_ads_cls,
                redirect_stdout(buf_metrics),
            ):
                mock_client = mock_ads_cls.from_config.return_value
                mock_client.is_configured.return_value = True
                mock_client.fetch_historical_metrics.return_value = {
                    "results": [
                        {
                            "text": "fers annuity calculator",
                            "close_variants": ["fers retirement calculator"],
                            "avg_monthly_searches": 14800,
                            "monthly_search_volumes": [
                                {"year": 2026, "month": "OCTOBER", "monthly_searches": 14800},
                                {"year": 2026, "month": "NOVEMBER", "monthly_searches": 14800},
                            ],
                        },
                        {
                            "text": "zero niche tool",
                            "close_variants": [],
                            "avg_monthly_searches": 0,
                            "monthly_search_volumes": [],
                        },
                        {
                            "text": "brand new unrecorded",
                            "close_variants": [],
                            "avg_monthly_searches": None,
                            "monthly_search_volumes": [],
                        },
                    ]
                }
                rc_metrics = cli_main(
                    [
                        "--env",
                        str(env_file),
                        "--json",
                        "ads-metrics",
                        "--keywords",
                        "fers annuity calculator",
                        "zero niche tool",
                        "brand new unrecorded",
                        "--type",
                        "tool",
                        "--limit",
                        "25",
                        "--no-save",
                    ]
                )
            self.assertEqual(rc_metrics, 0)
            metrics_out = json.loads(buf_metrics.getvalue())
            self.assertEqual(metrics_out["command"], "ads-metrics")
            self.assertTrue(metrics_out["ok"])
            self.assertFalse(metrics_out["saved"])
            self.assertEqual(metrics_out["saved_count"], 0)
            self.assertEqual(len(metrics_out["items"]), 3)
            self.assertEqual(metrics_out["items"][0]["text"], "fers annuity calculator")
            self.assertEqual(
                metrics_out["items"][0]["close_variants"], ["fers retirement calculator"]
            )
            self.assertEqual(metrics_out["items"][0]["avg_monthly_searches"], 14800)
            self.assertEqual(metrics_out["items"][0]["monthly_search_volumes_count"], 2)
            self.assertEqual(metrics_out["items"][1]["avg_monthly_searches"], 0)
            self.assertIsNone(metrics_out["items"][2]["avg_monthly_searches"])

    def test_calibrated_audit_controls_post_peak_slots_dr_delivery_and_new_term(self) -> None:
        from keyword_radar.analyzers import evaluate_with_formula

        # 1. FERS annuity calculator: 14,800/mo stable, KD 13.3, weakest DR 16 (~17 RDs), pure calculator
        sc_fers = evaluate_with_formula(
            "fers annuity calculator",
            "tool",
            demand_trend=86.0,
            competition_friendly=90.0,
            timeliness=72.0,
            web_intent_fit=92.0,
            monetization=85.0,
            compliance_safety=95.0,
            freshness="evergreen",
            search_volume_us=14800,
            contestable_slots=8,
            weakest_competitor_dr=16.0,
            weakest_competitor_rd=17,
            demand_verified=True,
        )
        self.assertGreaterEqual(sc_fers.total_score, 80.0)
        self.assertEqual(sc_fers.priority_tier, "S")
        self.assertEqual(sc_fers.verdict, "go_new_site")
        self.assertEqual(sc_fers.delivery_cost_score, 95.0)

        # 2. Rob run guide: unverified planner volume + 4 contestable slots + DR 54 floor -> heavily downgraded
        sc_rob = evaluate_with_formula(
            "rob run guide",
            "guide",
            demand_trend=80.0,
            competition_friendly=80.0,
            web_intent_fit=75.0,
            monetization=60.0,
            compliance_safety=85.0,
            demand_verified=False,
            contestable_slots=4,
            weakest_competitor_dr=54.0,
            weakest_competitor_rd=855,
        )
        self.assertLessEqual(sc_rob.demand_score, 28.0)
        self.assertLessEqual(sc_rob.new_site_friendly, 45.0)
        self.assertIn(sc_rob.verdict, ("reject", "watch"))
        self.assertLess(sc_rob.total_score, 58.0)

        # 3. Pantone birth chart: 60,500 -> 880 collapse + strong trademark -> forced reject
        pantone_months = [
            {"year": 2026, "month": "JUNE", "monthly_searches": 2400},
            {"year": 2026, "month": "JULY", "monthly_searches": 60500},
            {"year": 2026, "month": "AUGUST", "monthly_searches": 12100},
            {"year": 2026, "month": "SEPTEMBER", "monthly_searches": 2400},
            {"year": 2026, "month": "OCTOBER", "monthly_searches": 880},
        ]
        sc_pantone = evaluate_with_formula(
            "pantone birth chart",
            "tool",
            demand_trend=75.0,
            competition_friendly=65.0,
            web_intent_fit=85.0,
            monetization=60.0,
            compliance_safety=25.0,
            search_volume_us=5400,
            monthly_search_volumes=pantone_months,
        )
        self.assertTrue(sc_pantone.post_peak_collapse)
        self.assertIn("post_peak_collapse", sc_pantone.trap_flags)
        self.assertEqual(sc_pantone.verdict, "reject")
        self.assertLess(sc_pantone.total_score, 50.0)

        # 4. Loftia wiki: surging new game term with DR0/DR21 weak homepages -> promoted to go_new_site + fast track
        trend_loftia = TrendReport(
            keyword="loftia wiki",
            recent_7d_slope=0.45,
            is_new_term=True,
            age_days=18,
            ratio_vs_gpts=0.55,
            pct_change_7d=1278.0,
            trend_stage="rising",
            provider="serpapi",
        )
        serp_loftia = _make_serp("loftia wiki", ["guide_wiki"] * 8 + ["video"] * 2, kd=12.0, volume=30, young_indices={1, 2})
        serp_loftia.weak_domain_homepages_count = 2
        serp_loftia.weakest_competitor_dr = 0.0
        serp_loftia.contestable_slots = 7
        sc_loftia = score_candidate("loftia wiki", "guide", trend=trend_loftia, serp=serp_loftia)
        self.assertEqual(sc_loftia.verdict, "go_new_site")
        self.assertEqual(sc_loftia.strategy_path, "new_term_fast_track")

    def test_ymyl_gov_all_old_serp_blocks_new_site(self) -> None:
        from keyword_radar.collectors.serp_client import SerpClient

        # Exact live SERP structure of 'fers annuity calculator': AI Overview + 2x opm.gov + Apple + 1997-2022 advisory sites
        serp_items = [
            SerpItem(position=1, url="https://www.opm.gov/retirement-center/fers-information/computation/", domain="www.opm.gov", title="Computation", is_homepage=False, domain_age_days=10650, detected_intent="guide_wiki"),
            SerpItem(position=2, url="https://www.stwserve.com/fers-retirement-calculator", domain="www.stwserve.com", title="FERS Retirement Calculator", is_homepage=False, domain_age_days=4899, detected_intent="online_tool"),
            SerpItem(position=3, url="https://www.fedweek.com/fers-csrs-calculator", domain="www.fedweek.com", title="FERS & CSRS Calculator", is_homepage=False, domain_age_days=10827, detected_intent="online_tool"),
            SerpItem(position=4, url="https://apps.apple.com/us/app/fers-calculator/id1", domain="apps.apple.com", title="FERS Calculator - App Store", is_homepage=False, domain_age_days=14530, detected_intent="download_or_app"),
            SerpItem(position=5, url="https://myfedbenefitshelp.com/calculators/", domain="myfedbenefitshelp.com", title="FERS Estimated Pension Calculator", is_homepage=False, domain_age_days=4681, detected_intent="online_tool"),
            SerpItem(position=6, url="https://www.opm.gov/calculators/federal-ball-park-estimator", domain="www.opm.gov", title="Federal Ball Park Estimator", is_homepage=False, domain_age_days=10650, detected_intent="online_tool"),
            SerpItem(position=7, url="https://www.myfeba.org/fers-retirement-calculator", domain="www.myfeba.org", title="FERS Retirement Calculator 2026", is_homepage=False, domain_age_days=1742, detected_intent="online_tool"),
            SerpItem(position=8, url="https://www.innovatefinancial.com/calculators/fers", domain="www.innovatefinancial.com", title="FERS Pension Calculator", is_homepage=False, domain_age_days=7287, detected_intent="online_tool"),
            SerpItem(position=9, url="https://www.duganbrown.com/fers-retirement-calculator", domain="www.duganbrown.com", title="FERS Retirement Calculator", is_homepage=False, domain_age_days=2175, detected_intent="online_tool"),
        ]
        raw_snap = SerpSnapshot(
            keyword="fers annuity calculator",
            items=serp_items,
            has_answer_box=True,
            search_volume_us=14800,
            keyword_difficulty=13.3,
            weakest_competitor_dr=16.0,
            provider="serper",
        )
        enriched = SerpClient()._with_board_metrics(raw_snap, enrich_domain_age=False)
        sc = score_candidate("fers annuity calculator", "tool", trend=None, serp=enriched)
        self.assertIn("ymyl_authority_wall", sc.trap_flags)
        self.assertIn("zero_click_trap", sc.trap_flags)
        self.assertNotEqual(sc.verdict, "go_new_site")
        self.assertEqual(sc.gate_results["gate3_board"]["status"], "fail")


if __name__ == "__main__":
    unittest.main()
