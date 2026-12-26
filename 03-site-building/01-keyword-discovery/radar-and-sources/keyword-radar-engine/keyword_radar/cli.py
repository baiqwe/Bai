"""Command-line interface for GeFeiSites Keyword Radar (`python3 -m keyword_radar.cli`)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from .config import load_config
from .models import SiteType, VALID_SITE_TYPES
from .pipeline import KeywordRadarPipeline


def _parse_site_type_filter(value: str) -> SiteType | None:
    if value == "all":
        return None
    if value in VALID_SITE_TYPES:
        return value  # type: ignore[return-value]
    raise ValueError(f"Invalid site type: {value!r}")


def _parse_keywords_arg(raw_keywords: Sequence[str] | None) -> list[str] | None:
    if not raw_keywords:
        return None
    parsed = [part.strip() for item in raw_keywords for part in item.split(",") if part.strip()]
    return parsed or None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="keyword_radar.cli",
        description="GeFeiSites automated keyword discovery, SERP validation, and site brief radar.",
    )
    parser.add_argument(
        "--env",
        type=Path,
        default=None,
        help="Optional path to .env configuration file.",
    )
    parser.add_argument(
        "--seeds",
        type=Path,
        default=None,
        help="Optional path to seeds.json configuration file.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON output.",
    )

    common_sub = argparse.ArgumentParser(add_help=False)
    common_sub.add_argument("--env", type=Path, default=argparse.SUPPRESS)
    common_sub.add_argument("--seeds", type=Path, default=argparse.SUPPRESS)
    common_sub.add_argument("--json", action="store_true", default=argparse.SUPPRESS)

    sub = parser.add_subparsers(dest="command", required=True)

    p_collect = sub.add_parser("collect", parents=[common_sub], help="Collect keyword signals from sitemaps, tech feeds, and trends RSS.")
    p_collect.add_argument(
        "--type",
        choices=("all", *VALID_SITE_TYPES),
        default="all",
        help="Target site category to collect.",
    )

    p_add = sub.add_parser("add", parents=[common_sub], help="Add manual candidate keywords to the radar queue.")
    p_add.add_argument("keywords", nargs="+", help="One or more keywords to enqueue.")
    p_add.add_argument(
        "--type",
        choices=VALID_SITE_TYPES,
        default=None,
        help="Optional site type hint for the manual keywords.",
    )

    p_analyze = sub.add_parser("analyze", parents=[common_sub], help="Classify, check SERP/trends, and score pending keywords.")
    p_analyze.add_argument(
        "--type",
        choices=("all", *VALID_SITE_TYPES),
        default="all",
        help="Filter pending keywords by site type.",
    )
    p_analyze.add_argument("--limit", type=int, default=20, help="Maximum pending keywords to analyze.")
    p_analyze.add_argument(
        "--offline",
        action="store_true",
        help="Skip live SERP/trends network calls and use cached DB data + heuristics only.",
    )

    p_report = sub.add_parser("report", parents=[common_sub], help="Export daily scorecard and GeFeiSites create_site briefs.")
    p_report.add_argument(
        "--type",
        choices=("all", *VALID_SITE_TYPES),
        default="all",
        help="Filter report candidates by site type.",
    )
    p_report.add_argument("--top", type=int, default=10, help="Top N candidates to include.")
    p_report.add_argument("--min-score", type=float, default=0.0, help="Minimum total score threshold.")

    p_run = sub.add_parser("run", parents=[common_sub], help="Execute full collect -> analyze -> report pipeline.")
    p_run.add_argument(
        "--type",
        choices=("all", *VALID_SITE_TYPES),
        default="all",
        help="Site type scope for collect, analyze, and report.",
    )
    p_run.add_argument("--limit", type=int, default=20, help="Maximum pending keywords to analyze.")
    p_run.add_argument("--top", type=int, default=10, help="Top N candidates to export in report.")
    p_run.add_argument("--min-score", type=float, default=0.0, help="Minimum score for brief export.")
    p_run.add_argument(
        "--offline",
        action="store_true",
        help="Analyze using cached DB snapshots and keyword heuristics only.",
    )

    p_pubspy = sub.add_parser("pubspy", parents=[common_sub], help="Fetch newly registered domains and keywords from PubSpy.")
    p_pubspy.add_argument("--days", type=int, default=30, help="Lookback window in days (default: 30).")
    p_pubspy.add_argument("--min-traffic", type=int, default=0, help="Minimum monthly traffic filter.")
    p_pubspy.add_argument("--limit", type=int, default=60, help="Maximum domain signals to emit.")
    p_pubspy.add_argument("--probe-top", type=int, default=40, help="Probe homepage titles for top N domains.")
    p_pubspy.add_argument(
        "--type",
        choices=("all", *VALID_SITE_TYPES),
        default="all",
        help="Filter inferred site type.",
    )
    p_pubspy.add_argument("--no-save", action="store_true", help="Do not persist collected signals to SQLite.")

    p_publishers = sub.add_parser(
        "publishers",
        parents=[common_sub],
        help="Discover prolific multi-site publishers via PubSpy and collect their recent domains.",
    )
    p_publishers.add_argument(
        "--days-active",
        type=int,
        default=90,
        help="Lookback window in days for prolific publishers (default: 90).",
    )
    p_publishers.add_argument(
        "--min-traffic",
        type=int,
        default=5000,
        help="Minimum monthly traffic anchor for proven publishers (default: 5000).",
    )
    p_publishers.add_argument(
        "--recent-days",
        type=int,
        default=30,
        help="Recent registration window in days for emitted domains (default: 30).",
    )
    p_publishers.add_argument(
        "--limit",
        type=int,
        default=40,
        help="Maximum domain signals to emit (default: 40).",
    )
    p_publishers.add_argument(
        "--probe-top",
        type=int,
        default=25,
        help="Probe homepage titles for top N domains (default: 25).",
    )
    p_publishers.add_argument(
        "--no-save",
        action="store_true",
        help="Do not persist collected signals to SQLite.",
    )

    p_expand = sub.add_parser(
        "expand",
        parents=[common_sub],
        help="Expand a seed keyword via autocomplete matrix, small expressions, and inner pages.",
    )
    p_expand.add_argument("keyword", help="Seed keyword to expand.")
    p_expand.add_argument(
        "--type",
        choices=VALID_SITE_TYPES,
        default=None,
        help="Optional site type (game, tool, or guide).",
    )
    p_expand.add_argument(
        "--save",
        action="store_true",
        help="Persist discovered small expressions to SQLite.",
    )

    p_roots = sub.add_parser(
        "roots",
        parents=[common_sub],
        help="Expand GeFei tool roots via Google/YouTube autocomplete matrix and optional rising trends.",
    )
    p_roots.add_argument(
        "--roots",
        nargs="*",
        default=None,
        help="Optional explicit root terms (defaults to seeds.json tool_roots).",
    )
    p_roots.add_argument(
        "--limit-roots",
        type=int,
        default=10,
        help="Maximum number of roots to expand (default: 10).",
    )
    p_roots.add_argument(
        "--type",
        choices=VALID_SITE_TYPES,
        default="tool",
        help="Site type hint for expanded roots (default: tool).",
    )
    p_roots.add_argument(
        "--no-youtube",
        action="store_true",
        help="Disable YouTube autocomplete suggestions.",
    )
    p_roots.add_argument(
        "--rising-trends",
        action="store_true",
        help="Also scan Google Trends rising queries for each root.",
    )
    p_roots.add_argument(
        "--save",
        action="store_true",
        help="Persist discovered keywords to SQLite.",
    )

    p_combo = sub.add_parser(
        "combo-loop",
        parents=[common_sub],
        help="Extract peer non-mega domains from SERP snapshots and collect their sitemap keywords.",
    )
    p_combo.add_argument(
        "--keywords",
        nargs="*",
        default=None,
        help="Optional keywords whose SERP snapshots to inspect.",
    )
    p_combo.add_argument(
        "--top",
        type=int,
        default=5,
        help="Top N scored candidates to inspect when --keywords is omitted (default: 5).",
    )
    p_combo.add_argument(
        "--max-urls",
        type=int,
        default=30,
        help="Maximum sitemap URLs per peer domain (default: 30).",
    )
    p_combo.add_argument(
        "--no-save",
        action="store_true",
        help="Do not persist collected signals to SQLite.",
    )

    p_import_csv = sub.add_parser(
        "import-csv",
        parents=[common_sub],
        help="Import keyword exports (Semrush/Ahrefs/GKP CSV) into SQLite.",
    )
    p_import_csv.add_argument("csv_path", type=Path, help="Path to CSV keyword export file.")
    p_import_csv.add_argument(
        "--type",
        choices=VALID_SITE_TYPES,
        default=None,
        help="Optional site type hint for imported keywords.",
    )
    p_import_csv.add_argument(
        "--min-volume",
        type=int,
        default=0,
        help="Minimum US monthly search volume filter (default: 0).",
    )
    p_import_csv.add_argument(
        "--max-kd",
        type=float,
        default=100.0,
        help="Maximum Keyword Difficulty filter (default: 100.0).",
    )
    p_import_csv.add_argument(
        "--min-cpc",
        type=float,
        default=0.0,
        help="Minimum CPC (USD) filter (default: 0.0).",
    )
    p_import_csv.add_argument(
        "--keep-nav",
        action="store_true",
        help="Keep navigational queries instead of excluding them.",
    )
    p_import_csv.add_argument(
        "--analyze",
        action="store_true",
        help="Run analyze_pending on imported keywords immediately.",
    )

    p_formula = sub.add_parser(
        "formula",
        parents=[common_sub],
        help="Compute calibrated 7-dimension site-building score + decoupled build stack.",
    )
    p_formula.add_argument("keyword", nargs="?", default=None, help="Single keyword to evaluate.")
    p_formula.add_argument("--type", choices=VALID_SITE_TYPES, default="tool", help="Recommended site type.")
    p_formula.add_argument("--demand", type=float, default=60.0, help="Verified demand score (0-100, weight 25%).")
    p_formula.add_argument("--competition", type=float, default=60.0, help="Board contestability score (0-100, weight 30%).")
    p_formula.add_argument("--timeliness", type=float, default=None, help="Timeliness & launch window score (0-100, weight 10%).")
    p_formula.add_argument("--delivery-cost", type=float, default=None, help="Delivery cost friendliness score (0-100, weight 15%).")
    p_formula.add_argument("--intent", type=float, default=75.0, help="Web intent fit score (0-100, weight 5%).")
    p_formula.add_argument("--monetize", type=float, default=70.0, help="Monetization score (0-100, weight 10%).")
    p_formula.add_argument("--lifespan", type=float, default=None, help="Legacy lifespan score (optional fallback for timeliness).")
    p_formula.add_argument("--safety", type=float, default=90.0, help="Compliance & trademark safety score (0-100, weight 5%).")
    p_formula.add_argument("--freshness", choices=("new", "resurgent", "evergreen", "unknown"), default="unknown")
    p_formula.add_argument("--contestable-slots", type=int, default=None, help="Remaining contestable Top-10 slots (<=4 caps board).")
    p_formula.add_argument("--weakest-dr", type=float, default=None, help="Weakest Top-10 competitor DR.")
    p_formula.add_argument("--weakest-rd", type=int, default=None, help="Weakest Top-10 competitor referring domains.")
    p_formula.add_argument("--demand-verified", action=argparse.BooleanOptionalAction, default=None, help="Whether demand is verified by Planner/Trends/New-word service.")
    p_formula.add_argument("--post-peak-collapse", action="store_true", help="Flag severe 12m post-peak traffic collapse.")
    p_formula.add_argument("--stack", choices=("gefei_native", "gefei_partial", "external_custom"), default=None)
    p_formula.add_argument("--stack-reason", default="")
    p_formula.add_argument("--can-rebrand", action="store_true", help="Allow Go verdict by using a non-trademark domain.")
    p_formula.add_argument("--first-seen", default="", help="First date >0 in Google Trends (YYYY-MM-DD).")
    p_formula.add_argument("--breakout", default="", help="Breakout surge date (YYYY-MM-DD).")
    p_formula.add_argument("--gpts-ratio", type=float, default=None, help="7-day heat ratio vs 'gpts'.")
    p_formula.add_argument("--stage", choices=("rising", "peaking", "declining", "flat", "unknown"), default="unknown")
    p_formula.add_argument("--dedicated-pages", type=int, default=None, help="Dedicated competing pages count.")
    p_formula.add_argument("--inner-candidates", type=int, default=None, help="Inner-page candidate count.")
    p_formula.add_argument("--short-hot", action="store_true", help="24h/4h short-window hot rescue flag.")
    p_formula.add_argument("--weak-homepages", type=int, default=None, help="Count of weak-domain homepages in Top 20.")
    p_formula.add_argument("--single-plus-inner", action="store_true", help="Counter-example: single domain + mega inner pages.")
    p_formula.add_argument("--unmet-gap", action="store_true", help="SERP mixes forums/videos/unrelated pages (intent gap).")
    p_formula.add_argument("--saturation", type=float, default=None, help="Domain suffix/hyphen/typo saturation ratio (0.0-1.0).")
    p_formula.add_argument("--rd-est", type=int, default=None, help="Estimated referring domains needed for Top 3.")
    p_formula.add_argument("--dev-hours", type=float, default=None, help="Available personal dev hours for MVP.")
    p_formula.add_argument("--backlink-budget", type=float, default=None, help="Available backlink budget in USD.")
    p_formula.add_argument("--batch-json", type=Path, default=None, help="JSON file with list of reviewed items.")
    p_formula.add_argument("--save", action="store_true", help="Persist scored items into SQLite.")

    p_domsat = sub.add_parser(
        "domain-saturation",
        parents=[common_sub],
        help="Check RDAP domain registration saturation across candidate, hyphenated, and typo stems.",
    )
    p_domsat.add_argument("keyword", help="Keyword to generate and check candidate domains for.")
    p_domsat.add_argument(
        "--type",
        choices=VALID_SITE_TYPES,
        default="tool",
        help="Target site type for domain stem templates (default: tool).",
    )

    p_ads_verify = sub.add_parser(
        "ads-verify",
        parents=[common_sub],
        help="Verify Google Ads OAuth credentials and read-only Keyword Plan historical metrics access.",
    )
    p_ads_verify.add_argument(
        "--keywords",
        nargs="*",
        default=None,
        help='Optional sample keywords to test (defaults to "fers annuity calculator", "string art generator").',
    )

    p_ads_metrics = sub.add_parser(
        "ads-metrics",
        parents=[common_sub],
        help="Fetch historical Google Ads search volumes and enrich cached SERP/trend snapshots.",
    )
    p_ads_metrics.add_argument(
        "--keywords",
        nargs="*",
        default=None,
        help="Optional explicit keywords to look up (defaults to DB pending/existing keywords).",
    )
    p_ads_metrics.add_argument(
        "--type",
        choices=("all", *VALID_SITE_TYPES),
        default="all",
        help="Filter DB keywords by site type when --keywords is omitted (default: all).",
    )
    p_ads_metrics.add_argument(
        "--limit",
        type=int,
        default=50,
        help="Maximum DB keywords to look up when --keywords is omitted (default: 50).",
    )
    p_ads_metrics.add_argument(
        "--no-save",
        action="store_true",
        help="Do not persist enriched SerpSnapshot/TrendReport records to SQLite.",
    )

    p_audit = sub.add_parser(
        "audit",
        parents=[common_sub],
        help="Run the 5-layer 26-dimension + 4-veto keyword audit scorecard (0-5 scale).",
    )
    p_audit.add_argument("--batch-json", type=Path, required=True, help="JSON file with list of AuditInput items.")
    p_audit.add_argument(
        "--mode",
        choices=("standard", "deep", "full"),
        default="standard",
        help="standard=12 mandatory dims, deep=+5 optional dims, full=all 26 dims (default: standard).",
    )
    p_audit.add_argument("--scorecard", type=Path, default=None, help="Optional path to 26-dimension scorecard CSV.")
    p_audit.add_argument("--probe-pricing", action="store_true", help="Probe top competitor pricing pages for Dim #24.")
    p_audit.add_argument("--out-md", type=Path, default=None, help="Write fixed 4-section Markdown report to file.")
    p_audit.add_argument("--out-csv", type=Path, default=None, help="Write master audit CSV table to file.")

    p_radar_audit = sub.add_parser(
        "radar-audit",
        parents=[common_sub],
        help="One-command bridge: Discovery (找词) -> Enrichment -> 26-Dimension Audit (审核).",
    )
    p_radar_audit.add_argument("--keywords", nargs="*", default=None, help="Optional explicit keywords (skips DB discovery).")
    p_radar_audit.add_argument("--type", choices=("all", *VALID_SITE_TYPES), default="all", help="Site type filter.")
    p_radar_audit.add_argument("--collect", action="store_true", help="Run free multi-source collection before auditing.")
    p_radar_audit.add_argument("--limit", type=int, default=8, help="Max keywords to audit (default: 8).")
    p_radar_audit.add_argument("--mode", choices=("standard", "deep", "full"), default="standard")
    p_radar_audit.add_argument("--offline", action="store_true", help="Use cached DB snapshots only (0 API spend).")
    p_radar_audit.add_argument("--probe-pricing", action="store_true", help="Probe top competitor pricing pages for Dim #24.")
    p_radar_audit.add_argument("--out-md", type=Path, default=None, help="Output Markdown report path.")
    p_radar_audit.add_argument("--out-csv", type=Path, default=None, help="Output CSV report path.")
    p_radar_audit.add_argument("--no-sync-sheet", action="store_true", help="Skip auto-syncing audit results to Google Sheets.")

    p_dr = sub.add_parser(
        "dr",
        parents=[common_sub],
        help="Query official Ahrefs free Domain Rating (DR, 0-100) with SQLite cache and 60/min rate limit.",
    )
    p_dr.add_argument("domains", nargs="+", help="Domains or URLs to look up.")
    p_dr.add_argument("--version", choices=("dr3", "dr4"), default="dr3", help="Ahrefs DR version (default: dr3).")
    p_dr.add_argument("--no-cache", action="store_true", help="Bypass local SQLite DR cache.")

    p_bl = sub.add_parser(
        "backlink-scan",
        parents=[common_sub],
        help="Crawl active blog comment pages to spot newly launched indie domains posting backlinks.",
    )
    p_bl.add_argument("--sources", type=Path, default=None, help="JSON file of blog comment URLs (default: config/backlink_sources.json).")
    p_bl.add_argument("--max-pages", type=int, default=30, help="Max comment pages to crawl per run (default: 30).")
    p_bl.add_argument("--probe-top", type=int, default=15, help="Probe homepage title + RDAP age for top N domains (default: 15).")
    p_bl.add_argument("--limit", type=int, default=40, help="Max keyword signals to emit (default: 40).")
    p_bl.add_argument("--max-age-days", type=int, default=180, help="Drop domains confirmed older than N days via RDAP (default: 180; 0=disable).")
    p_bl.add_argument("--no-save", action="store_true", help="Do not upsert signals into SQLite.")
    p_bl.add_argument("--no-sync-sheet", action="store_true", help="Skip auto-syncing discovered sites to Google Sheets.")

    p_sh = sub.add_parser(
        "sheet-sync",
        parents=[common_sub],
        help="Push latest discovery pool from SQLite to Google Sheets (找词雷达池).",
    )
    p_sh.add_argument("--limit", type=int, default=100, help="Max recent keywords to sync (default: 100).")

    p_da = sub.add_parser(
        "discover-all",
        parents=[common_sub],
        help="One-command full discovery: collect + backlink-scan + AdSense publishers + Google Trends 51-roots -> coarse filter -> Google Ads -> Google Sheets.",
    )
    p_da.add_argument("--max-backlink-pages", type=int, default=35, help="Blog comment pages to crawl (default: 35).")
    p_da.add_argument("--backlink-probe-top", type=int, default=20, help="Probe homepage+RDAP for top N backlink domains (default: 20).")
    p_da.add_argument("--roots-limit", type=int, default=6, help="Number of 51-roots to query on Google Trends per run (default: 6; 0=skip).")
    p_da.add_argument("--publishers-days", type=int, default=14, help="Lookback days for AdSense publisher clusters (default: 14).")
    p_da.add_argument("--no-sync-sheet", action="store_true", help="Skip syncing to Google Sheets.")

    p_sys = sub.add_parser(
        "system-run",
        parents=[common_sub],
        help="Run unified 3-stage funnel: 9 pluggable channels -> EMD + Ads batch -> SerpAPI+DR audit -> Scorecard & Sheets.",
    )
    p_sys.add_argument("--channels", nargs="*", default=None, help="Run only specified channel IDs (space or comma separated).")
    p_sys.add_argument("--skip-channels", nargs="*", default=None, help="Skip specified channel IDs.")
    p_sys.add_argument("--list-channels", action="store_true", help="List all registered discovery channels and exit.")
    p_sys.add_argument("--serp-top", type=int, default=5, help="Top N candidates to send to SerpAPI + DR audit (default: 5).")
    p_sys.add_argument("--emd-top", type=int, default=40, help="Top N candidates for 6-TLD EMD squat check (default: 40).")
    p_sys.add_argument("--roots-limit", type=int, default=4, help="51-roots rotation count for trends_roots channel (default: 4).")
    p_sys.add_argument("--backlink-max-pages", type=int, default=0, help="Max blog comment pages to crawl (0=all merged URLs).")
    p_sys.add_argument("--output-dir", type=Path, default=None, help="Override output directory for MD/CSV/JSON artifacts.")
    p_sys.add_argument("--db", type=Path, default=None, help="Override SQLite database path.")
    p_sys.add_argument("--no-ads", action="store_true", help="Skip Google Ads batch volume check.")
    p_sys.add_argument("--no-serp", action="store_true", help="Skip SerpAPI + DR final audit.")
    p_sys.add_argument("--no-emd", action="store_true", help="Skip 6-TLD EMD squat check.")
    p_sys.add_argument("--no-sync", action="store_true", help="Skip Google Sheets sync.")
    p_sys.add_argument("--offline", action="store_true", help="Skip all network calls (dry run).")

    return parser


def _print_output(data: Any, as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, (list, dict)):
                print(f"{k}: {len(v)} items")
            else:
                print(f"{k}: {v}")
    else:
        print(data)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    config = load_config(env_path=args.env, seeds_path=args.seeds)
    pipeline = KeywordRadarPipeline(config=config)

    if args.command == "collect":
        signals = pipeline.collect(mode=args.type)
        summary = {
            "command": "collect",
            "type": args.type,
            "collected_count": len(signals),
            "sample_keywords": [s.keyword for s in signals[:10]],
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "add":
        ids = pipeline.add_manual_keywords(args.keywords, site_type=args.type)
        summary = {
            "command": "add",
            "added_count": len(ids),
            "ids": ids,
            "site_type": args.type,
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "analyze":
        st_filter = _parse_site_type_filter(args.type)
        scores = pipeline.analyze_pending(
            site_type=st_filter,
            limit=args.limit,
            fetch_serp=not args.offline,
            fetch_trends=not args.offline,
        )
        summary = {
            "command": "analyze",
            "type": args.type,
            "offline": args.offline,
            "analyzed_count": len(scores),
            "results": [
                {
                    "keyword": s.keyword,
                    "site_type": s.recommended_site_type,
                    "total_score": s.total_score,
                    "verdict": s.verdict,
                }
                for s in scores
            ],
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "report":
        st_filter = _parse_site_type_filter(args.type)
        report = pipeline.export_report(
            site_type=st_filter,
            min_score=args.min_score,
            top_n=args.top,
        )
        _print_output(
            report if args.json else {
                "command": "report",
                "total_candidates": report["total_candidates"],
                "eligible_briefs": report["eligible_briefs"],
                "scorecard_md": report["scorecard_md"],
                "briefs_md": report["briefs_md"],
            },
            as_json=args.json,
        )
        return 0

    if args.command == "run":
        st_filter = _parse_site_type_filter(args.type)
        signals = pipeline.collect(mode=args.type)
        roots_count = peer_count = 0
        if not args.offline and args.type in ("all", "tool"):
            roots_count = pipeline.expand_roots(max_roots=3, include_youtube=False, save=True)["saved_count"]
            if args.type == "all":
                peer_count = pipeline.run_combo_loop(top_n=3)["saved_count"]
        scores = pipeline.analyze_pending(
            site_type=st_filter,
            limit=args.limit,
            fetch_serp=not args.offline,
            fetch_trends=not args.offline,
        )
        report = pipeline.export_report(
            site_type=st_filter,
            min_score=args.min_score,
            top_n=args.top,
        )
        summary = {
            "command": "run",
            "root_signals": roots_count,
            "peer_signals": peer_count,
            "type": args.type,
            "collected_count": len(signals),
            "analyzed_count": len(scores),
            "total_candidates": report["total_candidates"],
            "eligible_briefs": report["eligible_briefs"],
            "scorecard_md": report["scorecard_md"],
            "briefs_md": report["briefs_md"],
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "pubspy":
        st_filter = _parse_site_type_filter(args.type)
        signals = pipeline.collect_pubspy(
            days=args.days,
            min_traffic=args.min_traffic,
            limit=args.limit,
            probe_top=args.probe_top,
            site_type=st_filter,
            save=not args.no_save,
        )
        summary = {
            "command": "pubspy",
            "days": args.days,
            "min_traffic": args.min_traffic,
            "type": args.type,
            "collected_count": len(signals),
            "items": [
                {
                    "keyword": s.keyword,
                    "site_type_hint": s.site_type_hint,
                    "domain": s.raw_meta.get("domain"),
                    "registered": s.raw_meta.get("registered"),
                    "traffic": s.raw_meta.get("traffic_display"),
                    "traffic_num": s.raw_meta.get("traffic_num"),
                    "title": s.raw_meta.get("title"),
                }
                for s in signals
            ],
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "publishers":
        signals = pipeline.collect_publisher_clusters(
            days_active=args.days_active,
            min_traffic_anchor=args.min_traffic,
            recent_days=args.recent_days,
            limit=args.limit,
            probe_top=args.probe_top,
            save=not args.no_save,
        )
        summary = {
            "command": "publishers",
            "days_active": args.days_active,
            "min_traffic": args.min_traffic,
            "recent_days": args.recent_days,
            "collected_count": len(signals),
            "saved": not args.no_save,
            "items": [
                {
                    "keyword": s.keyword,
                    "site_type_hint": s.site_type_hint,
                    "domain": s.raw_meta.get("domain"),
                    "registered": s.raw_meta.get("registered"),
                    "traffic": s.raw_meta.get("traffic_display"),
                    "traffic_num": s.raw_meta.get("traffic_num"),
                    "cluster_size": s.raw_meta.get("cluster_size"),
                    "title": s.raw_meta.get("title"),
                }
                for s in signals
            ],
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "expand":
        result = pipeline.expand_keyword_matrix(
            args.keyword,
            site_type=args.type,
            save=args.save,
        )
        summary = {
            "command": "expand",
            **result,
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "roots":
        parsed_roots = (
            [p.strip() for item in args.roots for p in item.split(",") if p.strip()]
            if args.roots
            else None
        )
        result = pipeline.expand_roots(
            roots=parsed_roots or None,
            max_roots=args.limit_roots,
            site_type=args.type,
            include_youtube=not args.no_youtube,
            include_rising_trends=args.rising_trends,
            save=args.save,
        )
        summary = {
            "command": "roots",
            **result,
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "combo-loop":
        parsed_kws = (
            [p.strip() for item in args.keywords for p in item.split(",") if p.strip()]
            if args.keywords
            else None
        )
        result = pipeline.run_combo_loop(
            keywords=parsed_kws or None,
            top_n=args.top,
            max_urls_per_site=args.max_urls,
            save=not args.no_save,
        )
        summary = {
            "command": "combo-loop",
            **result,
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "import-csv":
        result = pipeline.import_csv(
            args.csv_path,
            site_type=args.type,
            min_volume=args.min_volume,
            max_kd=args.max_kd,
            min_cpc=args.min_cpc,
            exclude_navigational=not args.keep_nav,
            run_analyze=args.analyze,
        )
        summary = {
            "command": "import-csv",
            **result,
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "formula":
        if args.batch_json is not None:
            raw = json.loads(args.batch_json.read_text(encoding="utf-8"))
            batch_items = raw if isinstance(raw, list) else raw.get("items", [])
        elif args.keyword:
            batch_items = [
                {
                    "keyword": args.keyword,
                    "site_type": args.type,
                    "demand_trend": args.demand,
                    "competition_friendly": args.competition,
                    "timeliness": args.timeliness,
                    "delivery_cost": args.delivery_cost,
                    "web_intent_fit": args.intent,
                    "monetization": args.monetize,
                    "lifespan_expansion": args.lifespan,
                    "compliance_safety": args.safety,
                    "freshness": args.freshness,
                    "contestable_slots": args.contestable_slots,
                    "weakest_competitor_dr": args.weakest_dr,
                    "weakest_competitor_rd": args.weakest_rd,
                    "demand_verified": args.demand_verified,
                    "post_peak_collapse": args.post_peak_collapse,
                    "build_stack": args.stack,
                    "stack_reason": args.stack_reason,
                    "can_rebrand_domain": args.can_rebrand,
                    "first_seen_date": args.first_seen,
                    "breakout_date": args.breakout,
                    "ratio_vs_gpts": args.gpts_ratio,
                    "trend_stage": args.stage,
                    "dedicated_pages": args.dedicated_pages,
                    "inner_candidates": args.inner_candidates,
                    "short_window_hot": args.short_hot,
                    "weak_domain_homepages": args.weak_homepages,
                    "single_domain_plus_mega_inner": args.single_plus_inner,
                    "unmet_intent_gap": args.unmet_gap,
                    "domain_saturation_ratio": args.saturation,
                    "top3_referring_domains_est": args.rd_est,
                    "dev_hours": args.dev_hours,
                    "backlink_budget_usd": args.backlink_budget,
                }
            ]
        else:
            raise ValueError("Provide a keyword or --batch-json for `formula`.")

        scored = pipeline.evaluate_formula_batch(batch_items, save=args.save)
        scored.sort(key=lambda x: -x.total_score)
        summary = {
            "command": "formula",
            "evaluated_count": len(scored),
            "saved": args.save,
            "items": [
                {
                    "keyword": s.keyword,
                    "site_type": s.recommended_site_type,
                    "priority_tier": s.priority_tier,
                    "total_score": s.total_score,
                    "verdict": s.verdict,
                    "strategy_path": s.strategy_path,
                    "demand_verified": s.demand_verified,
                    "post_peak_collapse": s.post_peak_collapse,
                    "contestable_slots": s.contestable_slots,
                    "weakest_competitor_dr": s.weakest_competitor_dr,
                    "delivery_cost_score": s.delivery_cost_score,
                    "gate_results": s.gate_results,
                    "typo_variants": s.typo_variants,
                    "multilingual_angles": s.multilingual_angles,
                    "landing_recommendation": s.landing_recommendation,
                    "recommendation_summary": s.recommendation_summary,
                    "build_stack": s.build_stack,
                    "stack_reason": s.stack_reason,
                    "score_breakdown": s.score_breakdown,
                    "domain_candidates": s.domain_candidates[:3],
                }
                for s in scored
            ],
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "domain-saturation":
        result = pipeline.check_domain_saturation(args.keyword, site_type=args.type)
        summary = {
            "command": "domain-saturation",
            **result,
        }
        _print_output(summary, as_json=args.json)
        return 0

    if args.command == "ads-verify":
        sample_kws = _parse_keywords_arg(args.keywords) or [
            "fers annuity calculator",
            "string art generator",
        ]
        result = pipeline.verify_google_ads(keywords=sample_kws)
        summary = {
            "command": "ads-verify",
            **result,
        }
        _print_output(summary, as_json=args.json)
        return 0 if result.get("ok") else 1

    if args.command == "ads-metrics":
        st_filter = _parse_site_type_filter(args.type)
        parsed_kws = _parse_keywords_arg(args.keywords)
        result = pipeline.enrich_google_ads_volumes(
            keywords=parsed_kws,
            site_type=st_filter,
            limit=args.limit,
            save=not args.no_save,
        )
        summary_items = [
            {
                "text": item.get("text", item.get("keyword", "")),
                "close_variants": item.get("close_variants", []),
                "avg_monthly_searches": item.get("avg_monthly_searches"),
                "monthly_search_volumes_count": item.get(
                    "monthly_search_volumes_count",
                    len(item.get("monthly_search_volumes") or []),
                ),
            }
            for item in result.get("items", [])
        ]
        summary = {
            "command": "ads-metrics",
            "ok": bool(result.get("ok", True)),
            "configured": result.get("configured", True),
            "site_type": args.type,
            "requested_count": result.get("requested_count", 0),
            "matched_count": result.get("matched_count", len(summary_items)),
            "saved": result.get("saved", not args.no_save),
            "saved_count": result.get("saved_count", 0),
            "items": summary_items,
        }
        for err_key in ("error", "error_code", "detail", "customers"):
            if err_key in result:
                summary[err_key] = result[err_key]
        _print_output(summary, as_json=args.json)
        if not args.json and summary_items:
            for item in summary_items:
                avg_val = item["avg_monthly_searches"]
                avg_str = "null" if avg_val is None else str(avg_val)
                variants_str = ", ".join(item["close_variants"]) or "-"
                print(
                    f"  - {item['text']}: avg_monthly_searches={avg_str}, "
                    f"close_variants=[{variants_str}], "
                    f"monthly_search_volumes={item['monthly_search_volumes_count']}"
                )
        return 0 if summary["ok"] else 1

    if args.command == "audit":
        from .analyzers.audit_agent import audit_batch, export_audit_csv, render_audit_markdown

        raw = json.loads(args.batch_json.read_text(encoding="utf-8"))
        batch_items = raw if isinstance(raw, list) else raw.get("items", [])
        reports = audit_batch(
            batch_items,
            default_mode=args.mode,
            scorecard_path=args.scorecard,
            seeds=pipeline.seeds,
            probe_pricing=args.probe_pricing,
        )
        md_text = render_audit_markdown(reports)
        if args.out_md is not None:
            args.out_md.parent.mkdir(parents=True, exist_ok=True)
            args.out_md.write_text(md_text, encoding="utf-8")
        if args.out_csv is not None:
            export_audit_csv(reports, args.out_csv)

        summary = {
            "command": "audit",
            "mode": args.mode,
            "audited_count": len(reports),
            "out_md": str(args.out_md) if args.out_md else None,
            "out_csv": str(args.out_csv) if args.out_csv else None,
            "items": [r.to_dict() for r in reports],
        }
        if args.json:
            _print_output(summary, as_json=True)
        else:
            print(md_text)
        return 0

    if args.command == "radar-audit":
        st_filter = _parse_site_type_filter(args.type)
        parsed_kws = _parse_keywords_arg(args.keywords)
        result = pipeline.run_radar_audit(
            keywords=parsed_kws,
            site_type=st_filter,
            collect_first=args.collect,
            limit=args.limit,
            mode=args.mode,
            offline=args.offline,
            probe_pricing=args.probe_pricing,
            out_md=args.out_md,
            out_csv=args.out_csv,
            sync_sheet=not args.no_sync_sheet,
        )
        if args.json:
            out_json = {k: v for k, v in result.items() if k != "markdown"}
            _print_output(out_json, as_json=True)
        else:
            print(result["markdown"])
        return 0

    if args.command == "dr":
        result = pipeline.fetch_domain_ratings(
            domains=list(args.domains),
            use_cache=not args.no_cache,
            version=args.version,
        )
        if args.json:
            _print_output(result, as_json=True)
        else:
            print(f"# {result['attribution']} ({result['version']})")
            for it in result["items"]:
                dr_s = f"DR {it['domain_rating']}" if it["domain_rating"] is not None else f"N/A ({it['error']})"
                tag = " [cached]" if it.get("cached") else ""
                print(f"- {it['domain'] or '(invalid)':30s} : {dr_s}{tag}")
        return 0

    if args.command == "backlink-scan":
        result = pipeline.scan_backlink_comments(
            sources_path=args.sources,
            max_pages=args.max_pages,
            probe_top=args.probe_top,
            limit=args.limit,
            max_domain_age_days=args.max_age_days,
            save=not args.no_save,
            sync_sheet=not args.no_sync_sheet,
        )
        if args.json:
            _print_output(result, as_json=True)
        else:
            print(
                f"Scanned {result['pages_ok']}/{result['pages_scanned']} comment pages -> "
                f"{result['domains_found']} domains ({result['new_domains']} brand-new), "
                f"emitted {result['collected_count']} signals."
            )
            for it in result["items"][:25]:
                reg = it.get("registered") or "n/a"
                print(
                    f"- [{it.get('status')}] {it['keyword']:30s} | {it.get('domain')} (reg={reg}, pages={it.get('hit_pages')})"
                )
        return 0

    if args.command == "sheet-sync":
        result = pipeline.sync_discovery_to_sheet(limit=args.limit)
        _print_output(result, as_json=args.json)
        return 0

    if args.command == "discover-all":
        result = pipeline.discover_all(
            max_backlink_pages=args.max_backlink_pages,
            backlink_probe_top=args.backlink_probe_top,
            roots_limit=args.roots_limit,
            publishers_days=args.publishers_days,
            sync_sheet=not args.no_sync_sheet,
        )
        _print_output(result, as_json=args.json)
        return 0

    if args.command == "system-run":
        from .channels import build_default_registry
        from .unified_runner import run_unified_system

        if args.list_channels:
            reg = build_default_registry()
            specs = [
                {"channel_id": s.channel_id, "name": s.display_name, "description": s.description}
                for s in reg.list_specs()
            ]
            _print_output({"channels": specs}, as_json=args.json)
            return 0

        ch_list = _parse_keywords_arg(args.channels)
        skip_list = _parse_keywords_arg(args.skip_channels)
        ch_opts: dict[str, Any] = {"roots_limit": args.roots_limit}
        if args.backlink_max_pages and args.backlink_max_pages > 0:
            ch_opts["backlink_max_pages"] = args.backlink_max_pages

        if args.db is not None:
            config.db_path = args.db

        result = run_unified_system(
            config,
            channels=ch_list,
            skip_channels=skip_list,
            serp_top=args.serp_top,
            emd_top=args.emd_top,
            no_ads=args.no_ads,
            no_serp=args.no_serp,
            no_emd=args.no_emd,
            no_sync=args.no_sync,
            offline=args.offline,
            output_dir=args.output_dir,
            channel_options=ch_opts,
        )
        _print_output(result, as_json=args.json)
        return 0

    parser.print_help()
    return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
