"""End-to-end orchestration pipeline for collecting, analyzing, scoring, and exporting GeFeiSites briefs."""

from __future__ import annotations

import json
import logging
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .analyzers.classifier import classify_site_type
from .analyzers.query_expander import (
    extract_core_keyword,
    generate_small_expressions,
    generate_typo_variants,
    suggest_inner_pages,
)
from .research import enrich, evidence_lines, research_fields
from .analyzers.scorer import _build_domain_candidates, evaluate_with_formula, score_candidate
from .collectors import PubSpyWatcher, SerpClient, SitemapWatcher, TechFeedCollector, TrendsClient

try:
    from .collectors import RdapClient
except ImportError:  # pragma: no cover - decoupled fallback before collector export lands
    RdapClient = None  # type: ignore[assignment,misc]

try:
    from .collectors import OpenSourceCollector
except ImportError:  # pragma: no cover - decoupled fallback before collector export lands
    OpenSourceCollector = None  # type: ignore[assignment,misc]

try:
    from .collectors import ComboLoopCollector
except ImportError:  # pragma: no cover - decoupled fallback before collector export lands
    ComboLoopCollector = None  # type: ignore[assignment,misc]

try:
    from .collectors import CsvKeywordImporter
except ImportError:  # pragma: no cover - decoupled fallback before collector export lands
    CsvKeywordImporter = None  # type: ignore[assignment,misc]

try:
    from .collectors.google_ads_client import (
        GoogleAdsApiError,
        GoogleAdsAuthError,
        GoogleAdsClient,
        GoogleAdsConfigError,
        GoogleAdsCustomerError,
        GoogleAdsError,
    )
except ImportError:
    try:
        from .collectors import GoogleAdsClient  # type: ignore[attr-defined,no-redef]
    except ImportError:  # pragma: no cover - decoupled fallback before collector lands
        GoogleAdsClient = None  # type: ignore[assignment,misc]

    class GoogleAdsError(Exception):
        """Fallback base Google Ads error before google_ads_client lands."""

    class GoogleAdsConfigError(GoogleAdsError):
        """Fallback Google Ads configuration error."""

    class GoogleAdsAuthError(GoogleAdsError):
        """Fallback Google Ads OAuth authentication error."""

    class GoogleAdsCustomerError(GoogleAdsError):
        """Fallback Google Ads customer ID selection error."""

    class GoogleAdsApiError(GoogleAdsError):
        """Fallback Google Ads REST API error."""
from .config import RadarConfig, load_seeds
from .db import RadarDB
from .integrations.gefei_bridge import (
    build_site_brief,
    export_briefs_json_and_md,
    prepare_domain_batch,
)
from .models import (
    KeywordCandidate,
    KeywordScore,
    RawSignal,
    SerpSnapshot,
    SiteBrief,
    SiteType,
    TrendReport,
    VALID_SITE_TYPES,
)

logger = logging.getLogger(__name__)


def _normalize_kw(keyword: str) -> str:
    return re.sub(r"\s+", " ", keyword.strip().lower())


def _extract_matrix_suggestions(matrix: Any) -> list[str]:
    if not isinstance(matrix, dict):
        return []
    suggestions: list[str] = []
    seen: set[str] = set()

    def _add(item: Any) -> None:
        if isinstance(item, str):
            norm = re.sub(r"\s+", " ", item).strip()
            key = norm.lower()
            if norm and key not in seen:
                seen.add(key)
                suggestions.append(norm)

    if isinstance(matrix.get("unique"), list):
        for item in matrix["unique"]:
            _add(item)
    if isinstance(matrix.get("base"), list):
        for item in matrix["base"]:
            _add(item)
    if isinstance(matrix.get("modifiers"), dict):
        for vals in matrix["modifiers"].values():
            if isinstance(vals, list):
                for item in vals:
                    _add(item)
    for k, vals in matrix.items():
        if k in ("unique", "base", "modifiers"):
            continue
        if isinstance(vals, list):
            for item in vals:
                _add(item)
    return suggestions


def _get_field(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    if hasattr(obj, "keys") and callable(getattr(obj, "keys")):
        try:
            return obj[name]
        except (KeyError, IndexError, TypeError):
            return default
    return getattr(obj, name, default)


def _parse_str_list(val: Any) -> list[str]:
    if val is None:
        return []
    if isinstance(val, list):
        return [str(x) for x in val]
    if isinstance(val, str):
        text = val.strip()
        if not text:
            return []
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(x) for x in parsed]
        except json.JSONDecodeError:
            pass
        return [text]
    return [str(val)]


def _parse_dict(val: Any) -> dict[str, Any]:
    if isinstance(val, dict):
        return dict(val)
    if isinstance(val, str):
        text = val.strip()
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
    return {}


def _parse_dict_list(val: Any) -> list[dict[str, str]]:
    if isinstance(val, list):
        return [
            {str(k): str(v) for k, v in item.items()}
            for item in val
            if isinstance(item, dict)
        ]
    if isinstance(val, str):
        text = val.strip()
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, list):
                    return [
                        {str(k): str(v) for k, v in item.items()}
                        for item in parsed
                        if isinstance(item, dict)
                    ]
            except json.JSONDecodeError:
                pass
    return []


def _coerce_keyword_score(item: Any) -> KeywordScore | None:
    if isinstance(item, KeywordScore):
        return item
    if isinstance(item, KeywordCandidate):
        return item.score

    nested_score = _get_field(item, "score")
    if isinstance(nested_score, KeywordScore):
        return nested_score
    if isinstance(nested_score, dict):
        item = nested_score

    keyword = _get_field(item, "keyword")
    if not keyword:
        return None

    rec_type = _get_field(item, "recommended_site_type") or _get_field(item, "site_type") or "tool"
    if rec_type not in (*VALID_SITE_TYPES, "reject"):
        rec_type = "tool"

    freshness = _get_field(item, "freshness", "unknown")
    if freshness not in ("new", "resurgent", "evergreen", "unknown"):
        freshness = "unknown"

    verdict = _get_field(item, "verdict", "watch")
    if verdict not in ("go_new_site", "inner_page_first", "watch", "reject"):
        verdict = "watch"

    tier = _get_field(item, "priority_tier", "B")
    if tier not in ("S", "A", "B", "C"):
        tier = "B"

    stack = _get_field(item, "build_stack", "gefei_native")
    if stack not in ("gefei_native", "gefei_partial", "external_custom"):
        stack = "gefei_native"

    raw_bd = _get_field(item, "score_breakdown")
    breakdown = {str(k): float(v) for k, v in raw_bd.items()} if isinstance(raw_bd, dict) else {}

    landing_rec = _get_field(item, "landing_recommendation", "watch")
    if landing_rec not in ("new_site_homepage", "inner_page", "watch", "reject"):
        landing_rec = "watch"

    strategy_path = _get_field(item, "strategy_path", "inner_page_cluster")
    if strategy_path not in (
        "new_term_fast_track",
        "evergreen_backlink_grind",
        "evergreen_ux_credits_grind",
        "inner_page_cluster",
        "reject",
    ):
        strategy_path = "inner_page_cluster"

    raw_kgr = _get_field(item, "kgr")
    kgr_val = float(raw_kgr) if raw_kgr is not None else None

    return KeywordScore(
        keyword=str(keyword),
        recommended_site_type=rec_type,
        freshness=freshness,
        total_score=float(_get_field(item, "total_score", 0.0) or 0.0),
        new_site_friendly=float(_get_field(item, "new_site_friendly", 0.0) or 0.0),
        demand_score=float(_get_field(item, "demand_score", 0.0) or 0.0),
        monetization_potential=float(_get_field(item, "monetization_potential", 0.0) or 0.0),
        verdict=verdict,
        reasons=_parse_str_list(_get_field(item, "reasons")),
        warnings=_parse_str_list(_get_field(item, "warnings")),
        trademark_risk=bool(_get_field(item, "trademark_risk", False)),
        small_expressions=_parse_str_list(_get_field(item, "small_expressions")),
        domain_candidates=_parse_str_list(_get_field(item, "domain_candidates")),
        score_breakdown=breakdown,
        priority_tier=tier,
        build_stack=stack,
        stack_reason=str(_get_field(item, "stack_reason", "") or ""),
        landing_recommendation=landing_rec,
        recommendation_summary=str(_get_field(item, "recommendation_summary", "") or ""),
        kgr=kgr_val,
        giant_inner_opportunity=bool(_get_field(item, "giant_inner_opportunity", False)),
        trap_flags=_parse_str_list(_get_field(item, "trap_flags")),
        gate_results=_parse_dict(_get_field(item, "gate_results")),
        strategy_path=strategy_path,
        typo_variants=_parse_str_list(_get_field(item, "typo_variants")),
        multilingual_angles=_parse_dict_list(_get_field(item, "multilingual_angles")),
        demand_verified=bool(_get_field(item, "demand_verified", False)),
        post_peak_collapse=bool(_get_field(item, "post_peak_collapse", False)),
        contestable_slots=_get_field(item, "contestable_slots"),
        weakest_competitor_dr=_get_field(item, "weakest_competitor_dr"),
        weakest_competitor_rd=_get_field(item, "weakest_competitor_rd"),
        delivery_cost_score=_get_field(item, "delivery_cost_score"),
        **research_fields(item if isinstance(item, dict) else vars(item)),
    )


_MISSING_ADS_CREDS_MSG = (
    "Google Ads credentials missing (require client_id, client_secret, "
    "refresh_token in config/.env or OAuth JSON)."
)


def _format_google_ads_error(exc: Exception, configured: bool = True) -> dict[str, Any]:
    """Convert a GoogleAdsError subclass into structured, secret-free diagnostic JSON."""
    error_code = getattr(exc, "error_code", None)
    if not error_code:
        if isinstance(exc, GoogleAdsConfigError):
            error_code = "config_error"
        elif isinstance(exc, GoogleAdsAuthError):
            error_code = "invalid_grant" if "invalid_grant" in str(exc).lower() else "auth_error"
        elif isinstance(exc, GoogleAdsCustomerError):
            error_code = "multiple_customers" if getattr(exc, "customers", None) else "customer_error"
        elif isinstance(exc, GoogleAdsApiError):
            status = getattr(exc, "status_code", None) or getattr(exc, "http_status", None)
            if status is not None:
                error_code = f"http_{status}"
            elif "403" in str(exc):
                error_code = "http_403"
            else:
                error_code = "api_error"
        else:
            error_code = "google_ads_error"

    detail = getattr(exc, "detail", None) or str(exc) or type(exc).__name__
    payload: dict[str, Any] = {
        "ok": False,
        "configured": False if isinstance(exc, GoogleAdsConfigError) else configured,
        "error_code": str(error_code),
        "detail": str(detail),
    }
    customers = getattr(exc, "customers", None)
    if customers:
        payload["customers"] = list(customers)
    status_code = getattr(exc, "status_code", None)
    if status_code is not None:
        payload["status_code"] = status_code
    error_status = getattr(exc, "error_status", None)
    if error_status:
        payload["error_status"] = str(error_status)
    return payload


def _extract_ads_metric_rows(response: Any) -> list[dict[str, Any]]:
    if isinstance(response, list):
        return [r for r in response if isinstance(r, dict)]
    if not isinstance(response, dict):
        return []
    for key in ("results", "items", "metrics"):
        val = response.get(key)
        if isinstance(val, list):
            return [r for r in val if isinstance(r, dict)]
    by_kw = response.get("by_keyword")
    if isinstance(by_kw, dict):
        rows: list[dict[str, Any]] = []
        for kw_key, row in by_kw.items():
            if isinstance(row, dict):
                item = dict(row)
                item.setdefault("text", kw_key)
                rows.append(item)
        return rows
    return []


def _parse_ads_metric_fields(row: dict[str, Any]) -> dict[str, Any]:
    km = row.get("keyword_metrics")
    if not isinstance(km, dict):
        km = row.get("keywordMetrics")
    if not isinstance(km, dict):
        km = {}

    if "avg_monthly_searches" in row:
        raw_avg = row.get("avg_monthly_searches")
    elif "avgMonthlySearches" in row:
        raw_avg = row.get("avgMonthlySearches")
    elif "avg_monthly_searches" in km:
        raw_avg = km.get("avg_monthly_searches")
    else:
        raw_avg = km.get("avgMonthlySearches")

    if raw_avg is None or raw_avg == "":
        avg_monthly_searches: int | None = None
    else:
        avg_monthly_searches = int(raw_avg)

    raw_variants = (
        row.get("close_variants")
        if "close_variants" in row
        else row.get("closeVariants", [])
    )
    close_variants = [str(v).strip() for v in (raw_variants or []) if str(v).strip()]

    if "monthly_search_volumes" in row:
        raw_monthly = row.get("monthly_search_volumes")
    elif "monthlySearchVolumes" in row:
        raw_monthly = row.get("monthlySearchVolumes")
    elif "monthly_search_volumes" in km:
        raw_monthly = km.get("monthly_search_volumes")
    else:
        raw_monthly = km.get("monthlySearchVolumes", [])
    monthly_search_volumes = [
        dict(entry) for entry in (raw_monthly or []) if isinstance(entry, dict)
    ]

    text = str(row.get("text") or row.get("keyword") or "").strip()
    return {
        "text": text,
        "avg_monthly_searches": avg_monthly_searches,
        "close_variants": close_variants,
        "monthly_search_volumes": monthly_search_volumes,
    }


def _index_ads_rows(
    response: Any,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    rows = _extract_ads_metric_rows(response)
    by_text: dict[str, dict[str, Any]] = {}
    by_variant: dict[str, dict[str, Any]] = {}
    for row in rows:
        parsed = _parse_ads_metric_fields(row)
        norm_text = _normalize_kw(parsed["text"])
        if norm_text and norm_text not in by_text:
            by_text[norm_text] = row
        for variant in parsed["close_variants"]:
            norm_var = _normalize_kw(variant)
            if norm_var and norm_var not in by_variant:
                by_variant[norm_var] = row
    if isinstance(response, dict) and isinstance(response.get("by_keyword"), dict):
        for kw_key, row in response["by_keyword"].items():
            if isinstance(row, dict):
                norm_k = _normalize_kw(str(kw_key))
                if norm_k and norm_k not in by_text:
                    by_text[norm_k] = row
    return by_text, by_variant


def _build_ads_serp_snapshot(
    client: Any,
    keyword: str,
    metric_row: dict[str, Any],
    parsed: dict[str, Any] | None = None,
) -> SerpSnapshot:
    info = parsed or _parse_ads_metric_fields(metric_row)
    now_iso = datetime.now(timezone.utc).isoformat()
    to_serp_fn = getattr(client, "to_serp_snapshot", None)
    candidate = to_serp_fn(keyword, metric_row) if callable(to_serp_fn) else None
    if isinstance(candidate, SerpSnapshot):
        if not candidate.fetched_at:
            candidate.fetched_at = now_iso
        if candidate.search_volume_us is None and info["avg_monthly_searches"] is not None:
            candidate.search_volume_us = info["avg_monthly_searches"]
        if not candidate.close_variants and info["close_variants"]:
            candidate.close_variants = list(info["close_variants"])
        if not candidate.monthly_search_volumes and info["monthly_search_volumes"]:
            candidate.monthly_search_volumes = list(info["monthly_search_volumes"])
        return candidate
    return SerpSnapshot(
        keyword=keyword,
        country="US",
        language="en",
        search_volume_us=info["avg_monthly_searches"],
        provider="google_ads",
        fetched_at=now_iso,
        close_variants=list(info["close_variants"]),
        monthly_search_volumes=list(info["monthly_search_volumes"]),
    )


def _build_ads_trend_report(
    client: Any,
    keyword: str,
    metric_row: dict[str, Any],
    parsed: dict[str, Any] | None = None,
) -> TrendReport:
    info = parsed or _parse_ads_metric_fields(metric_row)
    to_trend_fn = getattr(client, "to_trend_report", None)
    candidate = to_trend_fn(keyword, metric_row) if callable(to_trend_fn) else None
    if isinstance(candidate, TrendReport):
        return candidate
    series = [
        int(m.get("monthly_searches") or m.get("monthlySearches") or 0)
        for m in info["monthly_search_volumes"][-12:]
    ]
    avg_val = info["avg_monthly_searches"]
    est_daily = round(avg_val / 30) if avg_val is not None else None
    return TrendReport(
        keyword=keyword,
        timeframe="12m",
        estimated_daily_searches=est_daily,
        series_12m=series,
        provider="google_ads",
    )


def _merge_ads_into_serp(
    existing: SerpSnapshot | None,
    ads_serp: SerpSnapshot,
) -> tuple[SerpSnapshot, bool]:
    """Merge Google Ads historical metrics onto a cached SerpSnapshot without clobbering organic items."""
    now_iso = datetime.now(timezone.utc).isoformat()
    if existing is None:
        if not ads_serp.fetched_at:
            ads_serp.fetched_at = now_iso
        return ads_serp, False

    has_organic_items = bool(existing.items)
    if (
        has_organic_items
        or existing.provider not in ("none", "unconfigured")
        or existing.keyword_difficulty is not None
        or existing.autocomplete
        or existing.allintitle_count is not None
    ):
        if ads_serp.search_volume_us is not None:
            existing.search_volume_us = ads_serp.search_volume_us
        if ads_serp.close_variants or not existing.close_variants:
            existing.close_variants = list(ads_serp.close_variants)
        if ads_serp.monthly_search_volumes or not existing.monthly_search_volumes:
            existing.monthly_search_volumes = list(ads_serp.monthly_search_volumes)
        if existing.cpc_usd is None and ads_serp.cpc_usd is not None:
            existing.cpc_usd = ads_serp.cpc_usd
        if existing.provider in ("none", "unconfigured") and ads_serp.provider not in ("none", "unconfigured"):
            existing.provider = ads_serp.provider
        existing.fetched_at = max(now_iso, existing.fetched_at) if existing.fetched_at else now_iso
        return existing, has_organic_items

    ads_serp.fetched_at = (
        max(now_iso, existing.fetched_at, ads_serp.fetched_at)
        if existing.fetched_at
        else (ads_serp.fetched_at or now_iso)
    )
    return ads_serp, False


class KeywordRadarPipeline:
    """Coordinates signal collection, SERP/trend analysis, scoring, and GeFeiSites export."""

    def __init__(self, config: RadarConfig, db: RadarDB | None = None) -> None:
        self.config = config
        self._external_db = db
        self.seeds: dict[str, Any] = (
            load_seeds(config.seeds_path)
            if config.seeds_path and Path(config.seeds_path).exists()
            else {}
        )

    @contextmanager
    def _db_session(self) -> Iterator[RadarDB]:
        if self._external_db is not None:
            yield self._external_db
        else:
            with RadarDB(self.config.db_path) as db:
                yield db

    def collect(self, mode: str = "all") -> list[RawSignal]:
        """Run configured collectors for `game`, `tool`, `guide`, or `all`."""
        if mode not in ("all", *VALID_SITE_TYPES):
            raise ValueError(f"Unsupported collect mode: {mode!r}")

        target_types: tuple[SiteType, ...] = (
            VALID_SITE_TYPES if mode == "all" else (mode,)  # type: ignore[assignment]
        )

        collected: list[RawSignal] = []
        errors: list[str] = []

        with self._db_session() as db:
            run_id = db.start_run(f"collect:{mode}")
            try:
                sitemap_watcher = SitemapWatcher(timeout=self.config.http_timeout)
                tech_collector = TechFeedCollector(timeout=self.config.http_timeout)
                trends_client = TrendsClient(
                    serpapi_key=self.config.serpapi_key,
                    timeout=self.config.http_timeout,
                )

                for st in target_types:
                    section = self.seeds.get(st, {})
                    raw_sitemaps = section.get("sitemaps", [])
                    sitemaps: list[dict[str, Any]] = []
                    for entry in raw_sitemaps:
                        if isinstance(entry, dict) and entry.get("url"):
                            item = dict(entry)
                            item.setdefault("site_type", st)
                            sitemaps.append(item)
                        elif isinstance(entry, str) and entry.strip():
                            sitemaps.append({"url": entry.strip(), "site_type": st})
                    if sitemaps:
                        try:
                            signals = sitemap_watcher.collect(sitemaps, db=db)
                            for sig in signals:
                                if sig.site_type_hint is None:
                                    sig.site_type_hint = st
                                collected.append(sig)
                        except Exception as exc:  # pragma: no cover - defensive runtime guard
                            logger.warning("SitemapWatcher failed for %s: %s", st, exc)
                            errors.append(f"sitemap:{st}: {exc}")

                    if st == "tool":
                        feed_sources = list(
                            section.get("tech_feeds", ["github_trending", "huggingface"])
                        )
                        if feed_sources:
                            try:
                                feed_signals = tech_collector.collect_all(sources=feed_sources)
                                for sig in feed_signals:
                                    if sig.site_type_hint is None:
                                        sig.site_type_hint = "tool"
                                    collected.append(sig)
                            except Exception as exc:  # pragma: no cover
                                logger.warning("TechFeedCollector failed: %s", exc)
                                errors.append(f"tech_feeds: {exc}")

                if mode == "all":
                    geos = self.seeds.get("geos", ["US"])
                    for geo in geos[:1]:
                        try:
                            rss_signals = trends_client.fetch_rss_trending(geo=str(geo))
                            collected.extend(rss_signals)
                        except Exception as exc:  # pragma: no cover
                            logger.warning("Trends RSS failed for %s: %s", geo, exc)
                            errors.append(f"trends_rss:{geo}: {exc}")

                if OpenSourceCollector is not None:
                    open_sources = self.seeds.get(
                        "open_sources", ["steam_trending", "hn_show", "github_recent_ai"]
                    )
                    if open_sources:
                        try:
                            open_collector = OpenSourceCollector(timeout=self.config.http_timeout)
                            open_signals = open_collector.collect_all(sources=list(open_sources))
                            for sig in open_signals:
                                if mode != "all" and sig.site_type_hint != mode:
                                    continue
                                collected.append(sig)
                        except Exception as exc:  # pragma: no cover
                            logger.warning("OpenSourceCollector failed: %s", exc)
                            errors.append(f"open_sources: {exc}")

                pubspy_cfg = self.seeds.get("pubspy", {})
                if isinstance(pubspy_cfg, dict) and pubspy_cfg.get("enabled"):
                    try:
                        pubspy = PubSpyWatcher(
                            url=str(pubspy_cfg.get("url") or "https://pubspy-domains.indiegolden.com/"),
                            timeout=self.config.http_timeout,
                        )
                        ps_signals = pubspy.collect(
                            days=int(pubspy_cfg.get("days", 30)),
                            min_traffic=int(pubspy_cfg.get("min_traffic", 0)),
                            limit=int(pubspy_cfg.get("limit", 60)),
                            probe_top=int(pubspy_cfg.get("probe_top", 40)),
                            site_type=None if mode == "all" else mode,  # type: ignore[arg-type]
                        )
                        collected.extend(ps_signals)
                    except Exception as exc:  # pragma: no cover
                        logger.warning("PubSpyWatcher failed: %s", exc)
                        errors.append(f"pubspy: {exc}")

                saved = 0
                for sig in collected:
                    if sig.keyword and sig.keyword.strip():
                        db.upsert_signal(sig)
                        saved += 1

                db.finish_run(
                    run_id,
                    {
                        "mode": mode,
                        "collected": len(collected),
                        "saved": saved,
                        "errors": errors,
                    },
                )
            except Exception as exc:
                db.finish_run(run_id, {"mode": mode, "error": str(exc)})
                raise

        return collected

    def add_manual_keywords(
        self,
        keywords: list[str],
        site_type: SiteType | None = None,
    ) -> list[int]:
        """Insert manual seed keywords into the radar database."""
        if site_type is not None and site_type not in VALID_SITE_TYPES:
            raise ValueError(f"Unsupported site_type: {site_type!r}")

        now_iso = datetime.now(timezone.utc).isoformat()
        ids: list[int] = []
        with self._db_session() as db:
            for raw in keywords:
                kw = re.sub(r"\s+", " ", raw).strip()
                if not kw:
                    continue
                sig = RawSignal(
                    keyword=kw,
                    source="manual",
                    site_type_hint=site_type,
                    discovered_at=now_iso,
                )
                row_id = db.upsert_signal(sig)
                ids.append(row_id)
        return ids

    def _save_signals_run(
        self,
        run_mode: str,
        signals: list[RawSignal],
        run_meta: dict[str, Any],
    ) -> int:
        saved = 0
        with self._db_session() as db:
            run_id = db.start_run(run_mode)
            try:
                for sig in signals:
                    if sig.keyword and sig.keyword.strip():
                        db.upsert_signal(sig)
                        saved += 1
                db.finish_run(
                    run_id,
                    {**run_meta, "collected": len(signals), "saved": saved},
                )
            except Exception as exc:
                db.finish_run(run_id, {"error": str(exc)})
                raise
        return saved

    def collect_pubspy(
        self,
        days: int = 30,
        min_traffic: int = 0,
        limit: int = 60,
        probe_top: int = 40,
        site_type: SiteType | None = None,
        save: bool = True,
    ) -> list[RawSignal]:
        """Run PubSpyWatcher directly with custom window/traffic filters."""
        pubspy_cfg = self.seeds.get("pubspy", {}) if isinstance(self.seeds, dict) else {}
        url = str(pubspy_cfg.get("url") or "https://pubspy-domains.indiegolden.com/")
        watcher = PubSpyWatcher(url=url, timeout=self.config.http_timeout)
        signals = watcher.collect(
            days=days,
            min_traffic=min_traffic,
            limit=limit,
            probe_top=probe_top,
            site_type=site_type,
        )
        if save and signals:
            self._save_signals_run(
                f"pubspy:{site_type or 'all'}",
                signals,
                {"days": days, "min_traffic": min_traffic},
            )
        return signals

    def collect_publisher_clusters(
        self,
        days_active: int = 90,
        min_traffic_anchor: int = 5000,
        recent_days: int = 30,
        limit: int = 40,
        probe_top: int = 25,
        save: bool = True,
    ) -> list[RawSignal]:
        """Find prolific multi-site publishers via PubSpy and emit their recent domains."""
        pubspy_cfg = self.seeds.get("pubspy", {}) if isinstance(self.seeds, dict) else {}
        url = str(pubspy_cfg.get("url") or "https://pubspy-domains.indiegolden.com/")
        watcher = PubSpyWatcher(url=url, timeout=self.config.http_timeout)
        signals = watcher.find_prolific_publishers(
            days_active=days_active,
            min_traffic_anchor=min_traffic_anchor,
            recent_days=recent_days,
            limit=limit,
            probe_top=probe_top,
        )
        if save and signals:
            self._save_signals_run(
                "pubspy:publisher_clusters",
                signals,
                {
                    "days_active": days_active,
                    "min_traffic_anchor": min_traffic_anchor,
                    "recent_days": recent_days,
                },
            )
        return signals

    def expand_keyword_matrix(
        self,
        keyword: str,
        site_type: SiteType | None = None,
        save: bool = False,
    ) -> dict[str, Any]:
        """Expand a keyword via autocomplete matrix, small expressions, and inner-page ideas."""
        kw = re.sub(r"\s+", " ", keyword).strip()
        if not kw:
            raise ValueError("Keyword must not be empty")
        if site_type is not None and site_type not in VALID_SITE_TYPES:
            raise ValueError(f"Unsupported site_type: {site_type!r}")

        serp_client = SerpClient(
            serper_api_key=self.config.serper_api_key,
            serpapi_key=self.config.serpapi_key,
            dataforseo_login=self.config.dataforseo_login,
            dataforseo_password=self.config.dataforseo_password,
            timeout=self.config.http_timeout,
        )
        matrix = serp_client.expand_autocomplete_matrix(
            kw,
            site_type=site_type,
            country="US",
            language="en",
        )
        suggestions = _extract_matrix_suggestions(matrix)

        if site_type is not None:
            effective_site_type: SiteType = site_type
        else:
            cls_type, _, _ = classify_site_type(kw, serp=None, hint=None)
            effective_site_type = cls_type if cls_type in VALID_SITE_TYPES else "tool"

        core_kw = extract_core_keyword(kw)
        small_expressions = generate_small_expressions(
            kw,
            effective_site_type,
            autocomplete=suggestions,
        )
        inner_pages = suggest_inner_pages(
            kw,
            effective_site_type,
            related=suggestions,
        )

        saved_count = 0
        if save and small_expressions:
            now_iso = datetime.now(timezone.utc).isoformat()
            with self._db_session() as db:
                for expr in small_expressions:
                    clean_expr = re.sub(r"\s+", " ", expr).strip()
                    if not clean_expr:
                        continue
                    db.upsert_signal(
                        RawSignal(
                            keyword=clean_expr,
                            source="autocomplete_matrix",
                            site_type_hint=effective_site_type,
                            discovered_at=now_iso,
                            raw_meta={"seed_keyword": kw, "site_type": effective_site_type},
                        )
                    )
                    saved_count += 1

        return {
            "keyword": kw,
            "core_keyword": core_kw,
            "site_type": effective_site_type,
            "autocomplete_matrix": matrix,
            "autocomplete_suggestions": suggestions,
            "small_expressions": small_expressions,
            "inner_pages": inner_pages,
            "saved": save,
            "saved_count": saved_count,
        }

    def expand_roots(
        self,
        roots: list[str] | None = None,
        max_roots: int = 10,
        site_type: SiteType = "tool",
        include_youtube: bool = True,
        include_rising_trends: bool = False,
        save: bool = False,
    ) -> dict[str, Any]:
        """Expand GeFei tool roots via Google/YouTube autocomplete matrix and optional rising trends."""
        if site_type not in VALID_SITE_TYPES:
            raise ValueError(f"Unsupported site_type: {site_type!r}")

        raw_roots = list(self.seeds.get("tool_roots", [])) if roots is None else list(roots)
        selected_roots = [
            re.sub(r"\s+", " ", str(r)).strip()
            for r in raw_roots
            if str(r).strip()
        ][: max(0, max_roots)]

        serp_client = SerpClient(
            serper_api_key=self.config.serper_api_key,
            serpapi_key=self.config.serpapi_key,
            dataforseo_login=self.config.dataforseo_login,
            dataforseo_password=self.config.dataforseo_password,
            timeout=self.config.http_timeout,
        )

        now_iso = datetime.now(timezone.utc).isoformat()
        seen: set[str] = set()
        deduped_keywords: list[str] = []
        signals: list[RawSignal] = []
        per_root: dict[str, list[str]] = {}

        def _add_signal(
            kw_text: str,
            source: str,
            meta: dict[str, Any],
            st_hint: SiteType | None = None,
            source_url: str = "",
        ) -> None:
            clean = re.sub(r"\s+", " ", kw_text).strip()
            norm = _normalize_kw(clean)
            if not clean or norm in seen:
                return
            seen.add(norm)
            deduped_keywords.append(clean)
            signals.append(
                RawSignal(
                    keyword=clean,
                    source=source,
                    site_type_hint=st_hint or site_type,
                    source_url=source_url,
                    discovered_at=now_iso,
                    raw_meta=meta,
                )
            )

        for root in selected_roots:
            matrix = serp_client.expand_autocomplete_matrix(
                root,
                site_type=site_type,
                country="US",
                language="en",
                include_youtube=include_youtube,
            )
            suggestions = _extract_matrix_suggestions(matrix)
            root_list: list[str] = []
            for s in suggestions:
                clean_s = re.sub(r"\s+", " ", s).strip()
                if clean_s and clean_s not in root_list:
                    root_list.append(clean_s)
                _add_signal(
                    clean_s,
                    "autocomplete_matrix",
                    {"root": root, "site_type": site_type},
                )
            per_root[root] = root_list

        rising_signals: list[RawSignal] = []
        if include_rising_trends and selected_roots:
            trends_client = TrendsClient(
                serpapi_key=self.config.serpapi_key,
                timeout=self.config.http_timeout,
            )
            scan_fn = getattr(trends_client, "scan_roots_rising", None)
            if callable(scan_fn):
                try:
                    rising_signals = list(
                        scan_fn(selected_roots, geo="US", limit_per_root=5)
                    )
                    for rsig in rising_signals:
                        _add_signal(
                            rsig.keyword,
                            rsig.source or "trends_rising",
                            dict(rsig.raw_meta),
                            st_hint=rsig.site_type_hint,
                            source_url=rsig.source_url,
                        )
                except Exception as exc:  # pragma: no cover
                    logger.warning("TrendsClient.scan_roots_rising failed: %s", exc)

        saved_count = 0
        if save and signals:
            saved_count = self._save_signals_run(
                f"expand_roots:{site_type}",
                signals,
                {
                    "roots": selected_roots,
                    "include_youtube": include_youtube,
                    "include_rising_trends": include_rising_trends,
                },
            )

        return {
            "site_type": site_type,
            "roots": selected_roots,
            "include_youtube": include_youtube,
            "include_rising_trends": include_rising_trends,
            "per_root": per_root,
            "keywords": deduped_keywords,
            "discovered_count": len(deduped_keywords),
            "rising_count": len(rising_signals),
            "saved": save,
            "saved_count": saved_count,
        }

    def run_combo_loop(
        self,
        keywords: list[str] | None = None,
        top_n: int = 5,
        max_urls_per_site: int = 30,
        save: bool = True,
    ) -> dict[str, Any]:
        """Extract peer non-mega domains from SERP snapshots and collect their sitemap keywords."""
        if ComboLoopCollector is None:
            raise RuntimeError("ComboLoopCollector is not available")

        with self._db_session() as db:
            if keywords:
                target_keywords = [
                    re.sub(r"\s+", " ", k).strip() for k in keywords if k and k.strip()
                ]
            else:
                top_rows = db.list_top_candidates(limit=top_n)
                target_keywords = [
                    str(_get_field(row, "keyword", "")).strip()
                    for row in top_rows
                    if _get_field(row, "keyword")
                ]
                if not target_keywords:
                    kw_rows = db.list_keywords(limit=top_n)
                    target_keywords = [
                        str(_get_field(row, "keyword", "")).strip()
                        for row in kw_rows
                        if _get_field(row, "keyword")
                    ]

            has_serp_keys = bool(
                self.config.serper_api_key
                or self.config.serpapi_key
                or (self.config.dataforseo_login and self.config.dataforseo_password)
            )
            serp_client = (
                SerpClient(
                    serper_api_key=self.config.serper_api_key,
                    serpapi_key=self.config.serpapi_key,
                    dataforseo_login=self.config.dataforseo_login,
                    dataforseo_password=self.config.dataforseo_password,
                    db=db,
                    timeout=self.config.http_timeout,
                )
                if has_serp_keys
                else None
            )

            snapshots: list[SerpSnapshot] = []
            for kw in target_keywords:
                snap = db.get_cached_serp(kw, max_age_hours=24 * 365)
                if (snap is None or not snap.items) and serp_client is not None:
                    try:
                        fetched = serp_client.search(kw, country="US", language="en", use_cache=True, enrich_domain_age=True)
                        if fetched and fetched.provider not in ("none", "unconfigured"):
                            db.save_serp(fetched)
                            snap = fetched
                    except Exception as exc:  # pragma: no cover
                        logger.warning("ComboLoop SERP lookup failed for %r: %s", kw, exc)
                if snap is not None and snap.items:
                    snapshots.append(snap)

            sitemap_watcher = SitemapWatcher(timeout=self.config.http_timeout)
            collector = ComboLoopCollector(
                sitemap_watcher=sitemap_watcher,
                timeout=self.config.http_timeout,
            )
            peer_domains = collector.extract_peer_domains(snapshots, top_n_per_serp=3)
            signals = (
                collector.collect_from_domains(
                    peer_domains,
                    db=db if save else None,
                    max_urls_per_site=max_urls_per_site,
                )
                if peer_domains
                else []
            )

            saved_count = 0
            if save and signals:
                run_id = db.start_run("combo_loop")
                try:
                    for sig in signals:
                        if sig.keyword and sig.keyword.strip():
                            db.upsert_signal(sig)
                            saved_count += 1
                    db.finish_run(
                        run_id,
                        {
                            "keywords": target_keywords,
                            "peer_domains": peer_domains,
                            "collected": len(signals),
                            "saved": saved_count,
                        },
                    )
                except Exception as exc:
                    db.finish_run(run_id, {"error": str(exc)})
                    raise

        return {
            "keywords": target_keywords,
            "snapshots_used": len(snapshots),
            "peer_domains": peer_domains,
            "collected_count": len(signals),
            "saved": save,
            "saved_count": saved_count,
            "sample_keywords": [s.keyword for s in signals[:20]],
        }

    def import_csv(
        self,
        csv_path: str | Path,
        site_type: SiteType | None = None,
        min_volume: int = 0,
        max_kd: float = 100.0,
        min_cpc: float = 0.0,
        exclude_navigational: bool = True,
        run_analyze: bool = False,
    ) -> dict[str, Any]:
        """Import keyword exports (Semrush/Ahrefs/GKP CSV) into RadarDB and optionally analyze."""
        if site_type is not None and site_type not in VALID_SITE_TYPES:
            raise ValueError(f"Unsupported site_type: {site_type!r}")
        if CsvKeywordImporter is None:
            raise RuntimeError("CsvKeywordImporter is not available")

        importer = CsvKeywordImporter()
        records = importer.import_file(
            csv_path,
            site_type=site_type,
            min_volume=min_volume,
            max_kd=max_kd,
            min_cpc=min_cpc,
            exclude_navigational=exclude_navigational,
        )

        imported_count = 0
        serp_saved_count = 0
        imported_keywords: list[str] = []

        with self._db_session() as db:
            run_id = db.start_run("import_csv")
            try:
                for sig, serp_snap in records:
                    if sig.keyword and sig.keyword.strip():
                        db.upsert_signal(sig)
                        imported_count += 1
                        imported_keywords.append(sig.keyword.strip())
                        if serp_snap is not None:
                            db.save_serp(serp_snap)
                            serp_saved_count += 1
                db.finish_run(
                    run_id,
                    {
                        "csv_path": str(csv_path),
                        "imported": imported_count,
                        "serp_saved": serp_saved_count,
                    },
                )
            except Exception as exc:
                db.finish_run(run_id, {"error": str(exc)})
                raise

        analyzed_scores: list[KeywordScore] = []
        if run_analyze and imported_count > 0:
            has_serp_keys = bool(
                self.config.serper_api_key
                or self.config.serpapi_key
                or (self.config.dataforseo_login and self.config.dataforseo_password)
            )
            analyzed_scores = self.analyze_pending(
                site_type=site_type,
                limit=max(imported_count, 30),
                fetch_serp=has_serp_keys,
                fetch_trends=bool(self.config.serpapi_key),
            )

        return {
            "csv_path": str(csv_path),
            "site_type": site_type,
            "imported_count": imported_count,
            "serp_saved_count": serp_saved_count,
            "analyzed_count": len(analyzed_scores),
            "sample_keywords": imported_keywords[:20],
        }

    def verify_google_ads(self, keywords: list[str] | None = None) -> dict[str, Any]:
        """Verify Google Ads OAuth credentials and read-only Keyword Plan access."""
        if GoogleAdsClient is None:
            return {
                "ok": False,
                "configured": False,
                "error": "Google Ads client module is not available.",
            }
        try:
            client = GoogleAdsClient.from_config(self.config)
            if not client.is_configured():
                return {
                    "ok": False,
                    "configured": False,
                    "error": _MISSING_ADS_CREDS_MSG,
                }
            res = client.verify_readonly(sample_keywords=keywords)
            payload = dict(res) if isinstance(res, dict) else {"ok": bool(res)}
            payload.setdefault("ok", True)
            payload.setdefault("configured", True)
            return payload
        except (
            GoogleAdsConfigError,
            GoogleAdsAuthError,
            GoogleAdsCustomerError,
            GoogleAdsApiError,
            GoogleAdsError,
        ) as exc:
            return _format_google_ads_error(exc, configured=True)

    def enrich_google_ads_volumes(
        self,
        keywords: list[str] | None = None,
        site_type: SiteType | None = None,
        limit: int = 50,
        save: bool = True,
    ) -> dict[str, Any]:
        """Fetch historical Google Ads volumes and merge them into cached SERP/trend records."""
        if site_type is not None and site_type not in VALID_SITE_TYPES:
            raise ValueError(f"Unsupported site_type: {site_type!r}")

        target_keywords: list[str] = []
        seen_norm: set[str] = set()

        def _add_target(raw_kw: str) -> None:
            clean = re.sub(r"\s+", " ", str(raw_kw)).strip()
            norm = _normalize_kw(clean)
            if clean and norm not in seen_norm:
                seen_norm.add(norm)
                target_keywords.append(clean)

        if keywords is not None:
            for raw in keywords:
                _add_target(raw)
        else:
            with self._db_session() as db:
                for row in db.list_keywords(site_type=site_type, status="new", limit=limit):
                    _add_target(str(_get_field(row, "keyword", "")))
                    if len(target_keywords) >= limit:
                        break
                if len(target_keywords) < limit:
                    for row in db.list_keywords(site_type=site_type, status=None, limit=limit):
                        _add_target(str(_get_field(row, "keyword", "")))
                        if len(target_keywords) >= limit:
                            break

        if GoogleAdsClient is None:
            return {
                "ok": False,
                "configured": False,
                "error": "Google Ads client module is not available.",
                "site_type": site_type or "all",
                "requested_count": len(target_keywords),
                "matched_count": 0,
                "saved": save,
                "saved_count": 0,
                "items": [],
            }

        try:
            client = GoogleAdsClient.from_config(self.config)
            if not client.is_configured():
                return {
                    "ok": False,
                    "configured": False,
                    "error": _MISSING_ADS_CREDS_MSG,
                    "site_type": site_type or "all",
                    "requested_count": len(target_keywords),
                    "matched_count": 0,
                    "saved": save,
                    "saved_count": 0,
                    "items": [],
                }
            if not target_keywords:
                return {
                    "ok": True,
                    "configured": True,
                    "site_type": site_type or "all",
                    "requested_count": 0,
                    "matched_count": 0,
                    "saved": save,
                    "saved_count": 0,
                    "items": [],
                }
            response = client.fetch_historical_metrics(target_keywords)
        except (
            GoogleAdsConfigError,
            GoogleAdsAuthError,
            GoogleAdsCustomerError,
            GoogleAdsApiError,
            GoogleAdsError,
        ) as exc:
            err_payload = _format_google_ads_error(exc, configured=True)
            return {
                **err_payload,
                "site_type": site_type or "all",
                "requested_count": len(target_keywords),
                "matched_count": 0,
                "saved": save,
                "saved_count": 0,
                "items": [],
            }

        by_text, by_variant = _index_ads_rows(response)
        items: list[dict[str, Any]] = []
        saved_count = 0

        if save:
            with self._db_session() as db:
                run_id = db.start_run(f"ads_metrics:{site_type or 'all'}")
                try:
                    for kw in target_keywords:
                        norm_kw = _normalize_kw(kw)
                        matched_row = by_text.get(norm_kw) or by_variant.get(norm_kw)
                        if matched_row is None:
                            continue
                        parsed = _parse_ads_metric_fields(matched_row)
                        ads_serp = _build_ads_serp_snapshot(client, kw, matched_row, parsed=parsed)
                        existing_serp = db.get_cached_serp(kw, max_age_hours=24 * 365)
                        merged_serp, merged_existing = _merge_ads_into_serp(existing_serp, ads_serp)
                        db.save_serp(merged_serp)

                        ads_trend = _build_ads_trend_report(client, kw, matched_row, parsed=parsed)
                        db.save_trend(ads_trend)
                        saved_count += 1

                        items.append(
                            {
                                "keyword": kw,
                                "text": parsed["text"] or kw,
                                "close_variants": parsed["close_variants"],
                                "avg_monthly_searches": parsed["avg_monthly_searches"],
                                "monthly_search_volumes_count": len(parsed["monthly_search_volumes"]),
                                "monthly_search_volumes": parsed["monthly_search_volumes"],
                                "saved": True,
                                "merged_existing_serp": merged_existing,
                            }
                        )
                    db.finish_run(
                        run_id,
                        {
                            "site_type": site_type or "all",
                            "requested_count": len(target_keywords),
                            "matched_count": len(items),
                            "saved_count": saved_count,
                        },
                    )
                except Exception as exc:
                    db.finish_run(run_id, {"error": str(exc)})
                    raise
        else:
            for kw in target_keywords:
                norm_kw = _normalize_kw(kw)
                matched_row = by_text.get(norm_kw) or by_variant.get(norm_kw)
                if matched_row is None:
                    continue
                parsed = _parse_ads_metric_fields(matched_row)
                items.append(
                    {
                        "keyword": kw,
                        "text": parsed["text"] or kw,
                        "close_variants": parsed["close_variants"],
                        "avg_monthly_searches": parsed["avg_monthly_searches"],
                        "monthly_search_volumes_count": len(parsed["monthly_search_volumes"]),
                        "monthly_search_volumes": parsed["monthly_search_volumes"],
                        "saved": False,
                        "merged_existing_serp": False,
                    }
                )

        return {
            "ok": True,
            "configured": True,
            "site_type": site_type or "all",
            "requested_count": len(target_keywords),
            "matched_count": len(items),
            "saved": save,
            "saved_count": saved_count,
            "items": items,
        }

    def analyze_pending(
        self,
        site_type: SiteType | None = None,
        limit: int = 30,
        fetch_serp: bool = True,
        fetch_trends: bool = True,
    ) -> list[KeywordScore]:
        """Classify, fetch/lookup SERP & trends, score, and persist pending keywords."""
        scores: list[KeywordScore] = []

        with self._db_session() as db:
            run_id = db.start_run(f"analyze:{site_type or 'all'}")
            try:
                pending = db.list_keywords(site_type=site_type, status="new", limit=limit)
                trends_client = (
                    TrendsClient(
                        serpapi_key=self.config.serpapi_key,
                        timeout=self.config.http_timeout,
                    )
                    if fetch_trends
                    else None
                )
                serp_client = (
                    SerpClient(
                        serper_api_key=self.config.serper_api_key,
                        serpapi_key=self.config.serpapi_key,
                        dataforseo_login=self.config.dataforseo_login,
                        dataforseo_password=self.config.dataforseo_password,
                        db=db,
                        timeout=self.config.http_timeout,
                    )
                    if fetch_serp
                    else None
                )

                prepared: list[dict[str, Any]] = []
                for row in pending:
                    kw = str(_get_field(row, "keyword", "")).strip()
                    if not kw:
                        continue
                    norm_kw = str(_get_field(row, "normalized_keyword") or _normalize_kw(kw))
                    raw_hint = _get_field(row, "site_type") or _get_field(row, "site_type_hint")
                    hint: SiteType | None = raw_hint if raw_hint in VALID_SITE_TYPES else None

                    trend: TrendReport | None = None
                    if trends_client is not None:
                        try:
                            trend = trends_client.inspect_keyword(kw, compare_with_gpts=True)
                            db.save_trend(trend)
                        except Exception as exc:  # pragma: no cover
                            logger.warning("Trends inspect failed for %r: %s", kw, exc)
                            trend = db.get_latest_trend(kw)
                    else:
                        trend = db.get_latest_trend(kw)

                    serp: SerpSnapshot | None = None
                    autocomplete: list[str] = []
                    if serp_client is not None:
                        try:
                            serp = serp_client.search(kw, country="US", language="en", use_cache=True, enrich_domain_age=True)
                            if serp and serp.provider not in ("none", "unconfigured"):
                                prev_cached = db.get_cached_serp(kw, max_age_hours=24 * 365)
                                if prev_cached is not None:
                                    if (
                                        serp.search_volume_us is None
                                        and prev_cached.search_volume_us is not None
                                    ):
                                        serp.search_volume_us = prev_cached.search_volume_us
                                    if not serp.close_variants and prev_cached.close_variants:
                                        serp.close_variants = list(prev_cached.close_variants)
                                    if (
                                        not serp.monthly_search_volumes
                                        and prev_cached.monthly_search_volumes
                                    ):
                                        serp.monthly_search_volumes = list(
                                            prev_cached.monthly_search_volumes
                                        )
                                db.save_serp(serp)
                        except Exception as exc:  # pragma: no cover
                            logger.warning("SERP search failed for %r: %s", kw, exc)
                            serp = db.get_cached_serp(kw, max_age_hours=24 * 30)

                        if serp and serp.autocomplete:
                            autocomplete = list(serp.autocomplete)
                        else:
                            try:
                                autocomplete = serp_client.fetch_autocomplete(
                                    kw, country="US", language="en"
                                )
                            except Exception:
                                autocomplete = []
                    else:
                        serp = db.get_cached_serp(kw, max_age_hours=24 * 365)
                        if serp and serp.autocomplete:
                            autocomplete = list(serp.autocomplete)

                    prepared.append(
                        {
                            "keyword": kw,
                            "normalized_keyword": norm_kw,
                            "hint": hint,
                            "trend": trend,
                            "serp": serp,
                            "autocomplete": autocomplete,
                        }
                    )

                if fetch_serp and GoogleAdsClient is not None and prepared:
                    need_ads_kws = [
                        entry["keyword"]
                        for entry in prepared
                        if entry["serp"] is None or entry["serp"].search_volume_us is None
                    ]
                    if need_ads_kws:
                        try:
                            ads_client = GoogleAdsClient.from_config(self.config)
                            if ads_client.is_configured():
                                ads_resp = ads_client.fetch_historical_metrics(need_ads_kws)
                                by_text, by_variant = _index_ads_rows(ads_resp)
                                for entry in prepared:
                                    if (
                                        entry["serp"] is not None
                                        and entry["serp"].search_volume_us is not None
                                    ):
                                        continue
                                    kw = entry["keyword"]
                                    norm_kw = _normalize_kw(kw)
                                    matched_row = by_text.get(norm_kw) or by_variant.get(norm_kw)
                                    if matched_row is None:
                                        continue
                                    ads_serp = _build_ads_serp_snapshot(ads_client, kw, matched_row)
                                    merged_serp, _ = _merge_ads_into_serp(entry["serp"], ads_serp)
                                    entry["serp"] = merged_serp
                                    db.save_serp(merged_serp)
                                    if entry["trend"] is None and merged_serp.monthly_search_volumes:
                                        ads_trend = _build_ads_trend_report(ads_client, kw, matched_row)
                                        entry["trend"] = ads_trend
                                        db.save_trend(ads_trend)
                        except Exception as exc:  # pragma: no cover - graceful fallback
                            logger.warning(
                                "Google Ads historical volume lookup failed during analyze_pending: %s",
                                exc,
                            )

                for entry in prepared:
                    kw = entry["keyword"]
                    norm_kw = entry["normalized_keyword"]
                    hint = entry["hint"]
                    trend = entry["trend"]
                    serp = entry["serp"]
                    autocomplete = entry["autocomplete"]

                    rec_type, intent, cls_reasons = classify_site_type(kw, serp=serp, hint=hint)
                    score = score_candidate(
                        kw,
                        rec_type,
                        trend=trend,
                        serp=serp,
                        seeds=self.seeds,
                        autocomplete=autocomplete,
                    )

                    merged_reasons = list(cls_reasons)
                    for r in score.reasons:
                        if r not in merged_reasons:
                            merged_reasons.append(r)
                    score.reasons = merged_reasons
                    enrich(score, db.get_signals_for_keyword(kw), serp)

                    db.save_score(score)

                    if score.verdict == "reject":
                        new_status = "rejected"
                    elif score.verdict == "go_new_site":
                        new_status = "shortlisted"
                    else:
                        new_status = "analyzed"

                    resolved_site_type: SiteType | None = (
                        rec_type if rec_type != "reject" else hint
                    )
                    db.update_keyword_status(
                        norm_kw,
                        status=new_status,
                        site_type=resolved_site_type,
                        notes=f"intent={intent}; verdict={score.verdict}; score={score.total_score}",
                    )
                    scores.append(score)

                db.finish_run(
                    run_id,
                    {
                        "site_type": site_type or "all",
                        "analyzed": len(scores),
                        "shortlisted": sum(1 for s in scores if s.verdict == "go_new_site"),
                        "rejected": sum(1 for s in scores if s.verdict == "reject"),
                    },
                )
            except Exception as exc:
                db.finish_run(run_id, {"error": str(exc)})
                raise

        return scores

    def export_report(
        self,
        site_type: SiteType | None = None,
        min_score: float = 0.0,
        existing_sites: list[dict[str, Any]] | None = None,
        top_n: int = 20,
    ) -> dict[str, Any]:
        """Export daily scorecard (JSON + MD) and GeFeiSites create_site briefs."""
        out_dir = Path(self.config.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        candidates: list[KeywordScore] = []
        candidate_dicts: list[dict[str, Any]] = []
        volumes_by_kw: dict[str, int | None] = {}
        briefs: list[SiteBrief] = []

        with self._db_session() as db:
            raw_rows = db.list_top_candidates(site_type=site_type, limit=top_n)
            for row in raw_rows:
                sc = _coerce_keyword_score(row)
                if sc is None:
                    continue
                if sc.recommended_site_type == "reject" or sc.total_score < min_score:
                    continue
                candidates.append(sc)

                serp = db.get_cached_serp(sc.keyword, max_age_hours=24 * 365)
                if isinstance(row, dict) and "discovery_method" not in row.get("score", {}):
                    enrich(sc, db.get_signals_for_keyword(sc.keyword), serp)
                    if serp and serp.fetched_at:
                        sc.serp_observation += f" 快照时间：{serp.fetched_at}"
                vol = serp.search_volume_us if serp is not None else None
                volumes_by_kw[_normalize_kw(sc.keyword)] = vol

                c_dict = sc.to_dict()
                c_dict["avg_monthly_searches"] = vol
                c_dict["search_volume_us"] = vol
                if serp is not None and serp.close_variants:
                    c_dict["close_variants"] = list(serp.close_variants)
                candidate_dicts.append(c_dict)

                if sc.verdict in ("go_new_site", "inner_page_first", "watch"):
                    trend = db.get_latest_trend(sc.keyword)
                    briefs.append(
                        build_site_brief(
                            sc,
                            trend=trend,
                            serp=serp,
                            existing_sites=existing_sites,
                        )
                    )

        domain_batches = prepare_domain_batch(candidates, batch_size=20)
        briefs_json, briefs_md = export_briefs_json_and_md(briefs, out_dir)

        generated_at = datetime.now(timezone.utc).isoformat()
        scorecard_json = out_dir / "daily_scorecard.json"
        scorecard_md = out_dir / "daily_scorecard.md"

        report_payload = {
            "generated_at": generated_at,
            "site_type": site_type or "all",
            "min_score": min_score,
            "total_candidates": len(candidates),
            "eligible_briefs": len(briefs),
            "domain_batches": domain_batches,
            "candidates": candidate_dicts,
            "briefs": [b.to_dict() for b in briefs],
            "scorecard_json": str(scorecard_json),
            "scorecard_md": str(scorecard_md),
            "briefs_json": str(briefs_json),
            "briefs_md": str(briefs_md),
        }

        scorecard_json.write_text(
            json.dumps(report_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        scorecard_md.write_text(
            _render_scorecard_markdown(report_payload, candidates, volumes_by_kw=volumes_by_kw),
            encoding="utf-8",
        )

        return report_payload

    def evaluate_formula_batch(
        self,
        items: list[dict[str, Any]],
        save: bool = True,
    ) -> list[KeywordScore]:
        """Score reviewed candidates with the 6-parameter weighted formula and optionally persist."""
        results: list[KeywordScore] = []
        now_iso = datetime.now(timezone.utc).isoformat()

        def _build_score(entry: dict[str, Any]) -> KeywordScore:
            kw = str(entry["keyword"]).strip()
            st = entry.get("site_type", "tool")
            if st not in VALID_SITE_TYPES:
                st = "tool"
            score = evaluate_with_formula(
                kw,
                st,
                demand_trend=float(entry.get("demand_trend", 50.0)),
                competition_friendly=float(entry.get("competition_friendly", 50.0)),
                timeliness=entry.get("timeliness"),
                delivery_cost=entry.get("delivery_cost"),
                web_intent_fit=float(entry.get("web_intent_fit", 70.0)),
                monetization=float(entry.get("monetization", 65.0)),
                lifespan_expansion=entry.get("lifespan_expansion"),
                compliance_safety=float(entry.get("compliance_safety", 85.0)),
                freshness=str(entry.get("freshness", "unknown")),
                build_stack=entry.get("build_stack"),
                stack_reason=str(entry.get("stack_reason", "")),
                can_rebrand_domain=bool(entry.get("can_rebrand_domain", False)),
                first_seen_date=str(entry.get("first_seen_date", "")),
                breakout_date=str(entry.get("breakout_date", "")),
                ratio_vs_gpts=entry.get("ratio_vs_gpts"),
                trend_stage=str(entry.get("trend_stage", "unknown")),
                dedicated_pages=entry.get("dedicated_pages"),
                inner_candidates=entry.get("inner_candidates"),
                reasons=list(entry.get("reasons", [])),
                warnings=list(entry.get("warnings", [])),
                seeds=self.seeds,
                autocomplete=list(entry.get("autocomplete", [])),
                kgr=entry.get("kgr"),
                allintitle_count=entry.get("allintitle_count"),
                search_volume_us=entry.get("search_volume_us"),
                monthly_search_volumes=entry.get("monthly_search_volumes"),
                demand_verified=entry.get("demand_verified"),
                post_peak_collapse=entry.get("post_peak_collapse"),
                contestable_slots=entry.get("contestable_slots"),
                weakest_competitor_dr=entry.get("weakest_competitor_dr"),
                weakest_competitor_rd=entry.get("weakest_competitor_rd"),
                giant_inner_opportunity=bool(entry.get("giant_inner_opportunity", False)),
                trap_flags=list(entry.get("trap_flags", [])) if entry.get("trap_flags") is not None else None,
                has_answer_box=bool(entry.get("has_answer_box", False)),
                cpc_usd=entry.get("cpc_usd"),
                series_12m=list(entry.get("series_12m", [])) if entry.get("series_12m") is not None else None,
                age_days=entry.get("age_days"),
                short_window_hot=bool(entry.get("short_window_hot", False)),
                weak_domain_homepages=entry.get(
                    "weak_domain_homepages", entry.get("weak_domain_homepages_count")
                ),
                single_domain_plus_mega_inner=bool(entry.get("single_domain_plus_mega_inner", False)),
                unmet_intent_gap=bool(entry.get("unmet_intent_gap", False)),
                domain_saturation_ratio=entry.get("domain_saturation_ratio"),
                top3_referring_domains_est=entry.get("top3_referring_domains_est"),
                dev_hours=entry.get("dev_hours"),
                backlink_budget_usd=entry.get("backlink_budget_usd"),
                concurrent_sites=entry.get("concurrent_sites"),
            )

            for key, value in research_fields(entry).items():
                setattr(score, key, value)
            return score

        if not save:
            return [_build_score(e) for e in items if str(e.get("keyword", "")).strip()]

        with self._db_session() as db:
            run_id = db.start_run("formula_batch")
            try:
                for entry in items:
                    kw = str(entry.get("keyword", "")).strip()
                    if not kw:
                        continue
                    sc = _build_score(entry)
                    db.upsert_signal(
                        RawSignal(
                            keyword=kw,
                            source="review_formula",
                            site_type_hint=sc.recommended_site_type if sc.recommended_site_type != "reject" else None,
                            discovered_at=now_iso,
                        )
                    )
                    db.save_score(sc)
                    status = (
                        "rejected"
                        if sc.verdict == "reject"
                        else ("shortlisted" if sc.verdict == "go_new_site" else "analyzed")
                    )
                    db.update_keyword_status(
                        _normalize_kw(kw),
                        status=status,
                        site_type=sc.recommended_site_type if sc.recommended_site_type != "reject" else None,
                        notes=f"tier={sc.priority_tier}; stack={sc.build_stack}; score={sc.total_score}",
                    )
                    results.append(sc)
                db.finish_run(run_id, {"evaluated": len(results)})
            except Exception as exc:
                db.finish_run(run_id, {"error": str(exc)})
                raise

        return results

    def run_radar_audit(
        self,
        *,
        keywords: list[str] | None = None,
        site_type: SiteType | None = None,
        collect_first: bool = False,
        limit: int = 10,
        mode: str = "standard",
        offline: bool = False,
        probe_pricing: bool = False,
        out_md: Path | None = None,
        out_csv: Path | None = None,
        sync_sheet: bool = True,
    ) -> dict[str, Any]:
        """Unified one-command bridge: Discovery (找词) -> Enrichment -> 26-Dimension Audit (审核)."""
        from dataclasses import replace as dc_replace
        from .analyzers.audit_agent import (
            AuditInput,
            AuditReport,
            CompetitorSlot,
            audit_keyword,
            export_audit_csv,
            render_audit_markdown,
        )

        collected_count = 0
        if collect_first and not keywords:
            try:
                sigs = self.collect(mode=site_type or "all")
                collected_count += len(sigs)
            except Exception as exc:
                logger.warning("radar-audit collect stage failed: %s", exc)
            try:
                pub_sigs = self.collect_pubspy(
                    days=14, min_traffic=100, limit=30, probe_top=15, site_type=site_type, save=True
                )
                collected_count += len(pub_sigs)
            except Exception as exc:
                logger.warning("radar-audit pubspy stage failed: %s", exc)

        targets: list[tuple[str, SiteType]] = []
        seen_norms: set[str] = set()
        if keywords:
            for raw in keywords:
                kw = re.sub(r"\s+", " ", str(raw)).strip()
                norm = _normalize_kw(kw)
                if kw and norm not in seen_norms:
                    seen_norms.add(norm)
                    targets.append((kw, site_type or "tool"))
        else:
            with self._db_session() as db:
                # Pull a wide candidate pool so Ads-First batch screening never misses high-volume gems
                rows = db.get_new_keywords(site_type=site_type, limit=max(limit * 8, 80))
                for row in rows:
                    kw = str(_get_field(row, "keyword", "")).strip()
                    norm = _normalize_kw(kw)
                    if not kw or norm in seen_norms:
                        continue
                    hint = _get_field(row, "site_type") or _get_field(row, "site_type_hint")
                    st: SiteType = hint if hint in VALID_SITE_TYPES else (site_type or "tool")
                    seen_norms.add(norm)
                    targets.append((kw, st))

        # Stage 1: Ads-First Bulk Screening + Bare Head-Term Resolution (1 API call, 0 SerpAPI spend!)
        def _bare_head_candidate(raw_kw: str) -> str:
            cleaned = re.sub(
                r"\s+(?:game|online|free|app|tool|scanner|website|site|official)$",
                "",
                raw_kw.strip(),
                flags=re.IGNORECASE,
            ).strip()
            return cleaned if len(cleaned) >= 4 and cleaned.lower() != raw_kw.lower() else ""

        ads_metrics_by_kw: dict[str, dict[str, Any]] = {}
        ads_stats_by_kw: dict[str, dict[str, Any]] = {}
        if not offline and targets and GoogleAdsClient is not None:
            try:
                ads_client = GoogleAdsClient.from_config(self.config)
                if ads_client.is_configured():
                    from .collectors.google_ads_client import analyze_monthly_volumes

                    query_pool: list[str] = []
                    bare_map: dict[str, str] = {}
                    for kw, _ in targets:
                        query_pool.append(kw)
                        bare = _bare_head_candidate(kw)
                        if bare:
                            bare_map[_normalize_kw(kw)] = bare
                            query_pool.append(bare)

                    ads_resp = ads_client.fetch_historical_metrics(query_pool, detect_currency=True)
                    by_text, by_variant = _index_ads_rows(ads_resp)

                    resolved_targets: list[tuple[str, SiteType]] = []
                    resolved_seen: set[str] = set()
                    for kw, st in targets:
                        norm = _normalize_kw(kw)
                        row_orig = by_text.get(norm) or by_variant.get(norm)
                        bare = bare_map.get(norm)
                        row_bare = (by_text.get(_normalize_kw(bare)) or by_variant.get(_normalize_kw(bare))) if bare else None

                        def _latest_or_avg(row: dict[str, Any] | None) -> int:
                            if not row:
                                return -1
                            st_v = analyze_monthly_volumes(
                                list(row.get("monthly_search_volumes") or []),
                                avg_monthly_searches=row.get("avg_monthly_searches"),
                            )
                            return int(st_v["latest_month_volume"] if st_v["latest_month_volume"] is not None else (row.get("avg_monthly_searches") or -1))

                        chosen_kw = kw
                        chosen_row = row_orig
                        if bare and row_bare and _latest_or_avg(row_bare) > max(_latest_or_avg(row_orig) * 2, _latest_or_avg(row_orig) + 200):
                            chosen_kw = bare
                            chosen_row = row_bare

                        cnorm = _normalize_kw(chosen_kw)
                        if cnorm in resolved_seen:
                            continue
                        resolved_seen.add(cnorm)
                        resolved_targets.append((chosen_kw, st))
                        if chosen_row:
                            ads_metrics_by_kw[cnorm] = chosen_row
                            ads_stats_by_kw[cnorm] = analyze_monthly_volumes(
                                list(chosen_row.get("monthly_search_volumes") or []),
                                avg_monthly_searches=chosen_row.get("avg_monthly_searches"),
                            )

                    # Rank full pool by real Google Ads latest-month volume & breakout momentum before SERP spend
                    def _ads_rank_key(pair: tuple[str, SiteType]) -> tuple[int, int, int]:
                        cn = _normalize_kw(pair[0])
                        st_v = ads_stats_by_kw.get(cn)
                        row = ads_metrics_by_kw.get(cn)
                        if not row or not st_v:
                            return (0, 0, 0)  # unrecorded/vacuum terms after verified volume unless pool small
                        latest = int(st_v["latest_month_volume"] or 0)
                        avg = int(row.get("avg_monthly_searches") or 0)
                        is_breakout = 1 if (latest >= 1000 and avg > 0 and latest >= avg * 2) else 0
                        return (1 if max(latest, avg) >= 500 else 0, is_breakout, max(latest, avg))

                    resolved_targets.sort(key=_ads_rank_key, reverse=True)
                    targets = resolved_targets
            except Exception as exc:
                logger.warning("radar-audit Google Ads batch pre-screen failed: %s", exc)

        reports: list[AuditReport] = []
        today_str = datetime.now(timezone.utc).date().isoformat()
        with self._db_session() as db:
            serp_client = (
                SerpClient(
                    serper_api_key=self.config.serper_api_key,
                    serpapi_key=self.config.serpapi_key,
                    dataforseo_login=self.config.dataforseo_login,
                    dataforseo_password=self.config.dataforseo_password,
                    db=db,
                    timeout=self.config.http_timeout,
                )
                if (not offline and SerpClient is not None)
                else None
            )
            trends_client = (
                TrendsClient(serpapi_key=self.config.serpapi_key, timeout=self.config.http_timeout)
                if (not offline and TrendsClient is not None and self.config.serpapi_key)
                else None
            )
            rdap_client = RdapClient(timeout=min(self.config.http_timeout, 6)) if (not offline and RdapClient is not None) else None
            from .collectors.ahrefs_dr_client import AhrefsDrClient
            from .collectors.rdap_client import registrable_domain as _reg_domain

            ahrefs_client = AhrefsDrClient(
                api_key="" if offline else self.config.ahrefs_api_key,
                db=db,
                timeout=self.config.http_timeout,
                user_agent=self.config.user_agent,
            )

            for kw, st in targets[:limit]:
                cnorm = _normalize_kw(kw)
                ads_row = ads_metrics_by_kw.get(cnorm)
                ads_st = ads_stats_by_kw.get(cnorm)
                prev_serp = db.get_cached_serp(kw, max_age_hours=24 * 365)
                serp = prev_serp
                if serp_client is not None and (self.config.serper_api_key or self.config.serpapi_key or (self.config.dataforseo_login and self.config.dataforseo_password)):
                    try:
                        fresh = serp_client.search(kw, country="US", language="en", use_cache=True, num_results=10, enrich_domain_age=False)
                        if fresh and fresh.provider not in ("none", "unconfigured"):
                            if rdap_client is not None and fresh.items:
                                from .collectors.rdap_client import registrable_domain
                                enriched_items = []
                                for it in fresh.items[:10]:
                                    age = it.domain_age_days
                                    if age is None:
                                        rd = registrable_domain(it.domain)
                                        age = rdap_client.lookup_domain_age(rd)["domain_age_days"] if rd else None
                                    enriched_items.append(dc_replace(it, domain_age_days=age))
                                fresh = dc_replace(fresh, items=enriched_items)
                                fresh = serp_client._with_board_metrics(serp_client._with_item_counts(fresh), enrich_domain_age=False)
                            if ads_row is not None:
                                fresh.search_volume_us = ads_row.get("avg_monthly_searches")
                                fresh.monthly_search_volumes = list(ads_row.get("monthly_search_volumes") or [])
                                fresh.close_variants = list(ads_row.get("close_variants") or [])
                            elif prev_serp is not None:
                                if fresh.search_volume_us is None and prev_serp.search_volume_us is not None:
                                    fresh.search_volume_us = prev_serp.search_volume_us
                                if not fresh.monthly_search_volumes and prev_serp.monthly_search_volumes:
                                    fresh.monthly_search_volumes = list(prev_serp.monthly_search_volumes)
                                if not fresh.close_variants and prev_serp.close_variants:
                                    fresh.close_variants = list(prev_serp.close_variants)
                            db.save_serp(fresh)
                            serp = fresh
                    except Exception as exc:
                        logger.warning("radar-audit SERP lookup failed for %r: %s", kw, exc)

                # Only spend SerpAPI Trends calls when Google Ads has NO 12m data (planner vacuum window)
                trend = db.get_latest_trend(kw)
                has_ads_series = bool(ads_st and ads_st["months"] >= 6)
                if not has_ads_series and trends_client is not None and (trend is None or trend.provider == "unconfigured"):
                    try:
                        trend = trends_client.inspect_keyword(kw, compare_with_gpts=False)
                        db.save_trend(trend)
                    except Exception as exc:
                        logger.warning("radar-audit Trends lookup failed for %r: %s", kw, exc)

                top_items = serp.items[:10] if serp and serp.items else []
                dr_map: dict[str, float | None] = {}
                if top_items:
                    try:
                        dr_map = ahrefs_client.fetch_batch([it.domain for it in top_items])
                    except Exception as exc:
                        logger.warning("radar-audit Ahrefs DR lookup failed for %r: %s", kw, exc)

                comp_slots = [
                    CompetitorSlot(
                        position=it.position,
                        domain=it.domain,
                        url=it.url,
                        dr=dr_map.get(_reg_domain(it.domain)),
                        page_type="homepage" if it.is_homepage else "inner",
                        domain_age_days=it.domain_age_days,
                        slot_tag="dedicated" if it.is_dedicated_page else "unknown",
                    )
                    for it in top_items
                ]
                snap_date = (serp.fetched_at[:10] if serp and serp.fetched_at else today_str)
                avg_v = ads_row.get("avg_monthly_searches") if ads_row else (serp.search_volume_us if serp else None)
                latest_v = ads_st["latest_month_volume"] if ads_st else None
                in_vacuum = bool(ads_metrics_by_kw and avg_v is None and latest_v is None)
                inp = AuditInput(
                    keyword=kw,
                    site_type=st,
                    mode=mode,  # type: ignore[arg-type]
                    avg_monthly_searches=avg_v,
                    latest_month_searches=latest_v,
                    monthly_search_volumes=list(ads_row.get("monthly_search_volumes") or []) if ads_row else (list(serp.monthly_search_volumes) if serp and serp.monthly_search_volumes else []),
                    recent3_vs_prev3_pct=ads_st["recent3_vs_prev3_pct"] if ads_st else None,
                    is_new_term=bool(trend.is_new_term) if trend else in_vacuum,
                    in_planner_lag_window=in_vacuum,
                    data_cutoff_month=ads_st["latest_month_label"] if ads_st else "",
                    trends_stage=trend.trend_stage if trend else "unknown",
                    close_variants=list(ads_row.get("close_variants") or []) if ads_row else (list(serp.close_variants) if serp and serp.close_variants else []),
                    related_queries=list(serp.related_searches) if serp and serp.related_searches else [],
                    kd_score=serp.keyword_difficulty if serp else None,
                    ads_competition_index=ads_row.get("competition_index") if ads_row else None,
                    low_top_of_page_bid_usd=ads_row.get("low_top_of_page_bid_usd") if ads_row else None,
                    high_top_of_page_bid_usd=ads_row.get("high_top_of_page_bid_usd") if ads_row else None,
                    competitors=comp_slots,
                    top_results_count=len(serp.items[:10]) if serp and serp.items else None,
                    serp_snapshot=serp,
                    snapshot_date=snap_date,
                )
                reports.append(
                    audit_keyword(inp, seeds=self.seeds, probe_pricing=probe_pricing and not offline)
                )

        order = {"do_first": 0, "second_tier": 1, "practice": 2, "pending": 3, "do_not_touch": 4}
        reports.sort(key=lambda r: (order.get(r.verdict, 9), -(r.weighted_score if r.weighted_score is not None else -1.0)))

        md_path = Path(out_md) if out_md else (Path(self.config.output_dir) / "radar_audit_report.md")
        csv_path = Path(out_csv) if out_csv else (Path(self.config.output_dir) / "radar_audit_report.csv")
        md_text = render_audit_markdown(reports)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(md_text, encoding="utf-8")
        export_audit_csv(reports, csv_path)

        counts_by_verdict: dict[str, int] = {}
        for r in reports:
            counts_by_verdict[r.verdict] = counts_by_verdict.get(r.verdict, 0) + 1

        sheet_sync_res: dict[str, Any] | None = None
        if sync_sheet and not offline and reports:
            sheet_client = self._sheets_client()
            if sheet_client is not None:
                try:
                    sheet_sync_res = sheet_client.sync_audit_reports(reports)
                except Exception as exc:
                    logger.warning("radar-audit Google Sheets sync failed: %s", exc)
                    sheet_sync_res = {"error": str(exc)}

        return {
            "command": "radar-audit",
            "mode": mode,
            "offline": offline,
            "collected_count": collected_count,
            "audited_count": len(reports),
            "counts_by_verdict": counts_by_verdict,
            "out_md": str(md_path),
            "out_csv": str(csv_path),
            "sheet_sync": sheet_sync_res,
            "markdown": md_text,
            "items": [r.to_dict() for r in reports],
        }

    def _sheets_client(self) -> Any | None:
        if not self.config.google_sheets_id or self.config.google_sheets_token_path is None:
            return None
        from .integrations.google_sheets_sync import GoogleSheetsSync

        client = GoogleSheetsSync(
            sheet_id=self.config.google_sheets_id,
            token_path=self.config.google_sheets_token_path,
            timeout=max(self.config.http_timeout, 25),
            user_agent=self.config.user_agent,
        )
        return client if client.configured else None

    def sync_discovery_to_sheet(
        self,
        signals: list[Any] | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        """Push discovery signals (explicit list or latest DB pool) to Google Sheets `找词雷达池`."""
        client = self._sheets_client()
        if client is None:
            return {"synced": False, "error": "Google Sheets not configured"}
        items = list(signals) if signals is not None else []
        if signals is None:
            with self._db_session() as db:
                rows = db.list_keywords(limit=limit)
                for row in rows:
                    sigs = db.get_signals_for_keyword(row["keyword"])
                    meta = sigs[0].get("raw_meta", {}) if sigs else {}
                    src_url = sigs[0].get("source_url", "") if sigs else ""
                    items.append({
                        "keyword": row["keyword"],
                        "site_type": row.get("site_type") or "",
                        "source": row.get("source") or "",
                        "source_url": src_url,
                        "discovered_at": (row.get("last_seen_at") or "")[:10],
                        "raw_meta": meta,
                    })
        res = client.sync_discovery_signals(items)
        return {"synced": True, **res}

    def scan_backlink_comments(
        self,
        sources_path: str | Path | None = None,
        max_pages: int = 30,
        probe_top: int = 15,
        limit: int = 40,
        max_domain_age_days: int = 180,
        save: bool = True,
        sync_sheet: bool = True,
    ) -> dict[str, Any]:
        """Crawl active blog comment pages to discover brand-new indie domains posting backlinks."""
        from .collectors.backlink_comment_radar import BacklinkCommentRadar

        src_file = Path(sources_path) if sources_path else (Path(self.config.seeds_path).parent / "backlink_sources.json")
        urls = BacklinkCommentRadar.load_source_urls(src_file)
        radar = BacklinkCommentRadar(timeout=min(self.config.http_timeout, 10))
        with self._db_session() as db:
            res = radar.scan(
                source_urls=urls,
                db=db,
                max_pages=max_pages,
                probe_top=probe_top,
                limit=limit,
                max_domain_age_days=max_domain_age_days,
            )
            signals = res["signals"]
            saved = 0
            if save:
                for sig in signals:
                    db.upsert_signal(sig)
                    saved += 1
        sheet_sync_res: dict[str, Any] | None = None
        if sync_sheet and signals:
            sheet_client = self._sheets_client()
            if sheet_client is not None:
                try:
                    sheet_sync_res = sheet_client.sync_discovery_signals(signals)
                except Exception as exc:
                    logger.warning("backlink-scan Google Sheets sync failed: %s", exc)
                    sheet_sync_res = {"error": str(exc)}
        return {
            "command": "backlink-scan",
            "sources_file": str(src_file),
            "pages_scanned": res["pages_scanned"],
            "pages_ok": res["pages_ok"],
            "domains_found": res["domains_found"],
            "new_domains": res["new_domains"],
            "collected_count": len(signals),
            "saved": saved,
            "sheet_sync": sheet_sync_res,
            "items": [
                {
                    "keyword": s.keyword,
                    "site_type": s.site_type_hint,
                    "source": s.source,
                    "source_url": s.source_url,
                    **s.raw_meta,
                }
                for s in signals
            ],
        }

    @staticmethod
    def _is_discovery_noise(keyword: str, source: str) -> bool:
        kw = re.sub(r"\s+", " ", (keyword or "")).strip()
        words = kw.split()
        if len(kw) < 3 or len(words) > 7 or not re.search(r"[a-zA-Z]{2,}", kw):
            return True
        noise_re = re.compile(
            r"\b(nfl|nba|mlb|nhl|fifa|uefa|premier\s+league|champions\s+league|world\s+cup|"
            r"election|senate|congress|president|weather|forecast|stock\s+price|earnings|"
            r"killed|shooting|murder|arrested|earthquake|hurricane|death|obituary|"
            r"scores?|highlights|standings|playoffs|box\s+office|"
            r"nginx|pytorch|tensorflow|kubernetes|docker|nextjs|react\s+native|typescript|"
            r"python\s+sdk|mcp\s+server|cli-anything|bughunter|openvino|firecrawl|opensre|"
            r"last30days-skill|stitch-skills|subagents-mcp|minimind|plugins|superpowers|"
            r"app-store-compliance|ghost-downloader|autoclip|affine)\b",
            re.IGNORECASE,
        )
        if noise_re.search(kw):
            return True
        if source in ("github_trending", "github_recent_ai", "hn_show") and not re.search(
            r"\b(generator|calculator|converter|editor|maker|checker|detector|tester|solver|timer|game|puzzle|wiki|tool|chart|sheet|map|pdf|image|video|audio|ai)\b",
            kw,
            re.IGNORECASE,
        ):
            return True
        if source == "trends_rss" and not re.search(
            r"\b(game|wiki|guide|calculator|converter|generator|maker|editor|checker|test|quiz|solver|tool|timer|chart|map|code|codes|ai|app|download|puzzle|simulator)\b",
            kw,
            re.IGNORECASE,
        ):
            return True
        return False

    def discover_all(
        self,
        *,
        max_backlink_pages: int = 35,
        backlink_probe_top: int = 20,
        roots_limit: int = 6,
        publishers_days: int = 14,
        sync_sheet: bool = True,
    ) -> dict[str, Any]:
        """One-command full-channel discovery: multi-source + backlink-scan + AdSense publishers + Google Trends 51-roots -> coarse filter -> Google Ads batch -> Google Sheets."""
        all_signals: list[RawSignal] = []
        stage_counts: dict[str, int] = {}

        # 1. Free multi-source collect (Roblox, Steam, KnowYourMeme, Trends RSS, Sitemaps, PubSpy, HN, GitHub)
        try:
            c_sigs = self.collect(mode="all")
            all_signals.extend(c_sigs)
            stage_counts["collect"] = len(c_sigs)
        except Exception as exc:
            logger.warning("discover-all collect failed: %s", exc)
            stage_counts["collect"] = 0

        # 2. Blog-comment backlink pool crawler (runs every time!)
        try:
            bl_res = self.scan_backlink_comments(
                max_pages=max_backlink_pages,
                probe_top=backlink_probe_top,
                limit=40,
                save=True,
                sync_sheet=False,
            )
            bl_items = bl_res.get("items") or []
            for it in bl_items:
                all_signals.append(RawSignal(
                    keyword=it["keyword"],
                    source="backlink_comment_radar",
                    site_type_hint=it.get("site_type"),
                    source_url=it.get("source_url") or "",
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                    raw_meta={k: v for k, v in it.items() if k not in ("keyword", "site_type", "source", "source_url")},
                ))
            stage_counts["backlink_scan"] = len(bl_items)
        except Exception as exc:
            logger.warning("discover-all backlink-scan failed: %s", exc)
            stage_counts["backlink_scan"] = 0

        # 3. AdSense prolific publishers cluster (顺藤摸瓜)
        try:
            pub_sigs = self.collect_publisher_clusters(
                recent_days=publishers_days, limit=30, probe_top=15, save=True
            )
            all_signals.extend(pub_sigs)
            stage_counts["publishers"] = len(pub_sigs)
        except Exception as exc:
            logger.warning("discover-all publishers failed: %s", exc)
            stage_counts["publishers"] = 0

        # 4. Google Trends 51-roots rotation (if SerpAPI configured & roots_limit > 0)
        if roots_limit > 0 and self.config.serpapi_key and TrendsClient is not None:
            try:
                all_roots = list(self.seeds.get("tool_roots") or self.seeds.get("roots") or [])
                if all_roots:
                    day_idx = datetime.now(timezone.utc).timetuple().tm_yday
                    start = (day_idx * roots_limit) % len(all_roots)
                    slice_roots = [all_roots[(start + i) % len(all_roots)] for i in range(min(roots_limit, len(all_roots)))]
                    tc = TrendsClient(serpapi_key=self.config.serpapi_key, timeout=self.config.http_timeout)
                    r_sigs = list(tc.scan_roots_rising(slice_roots, geo="US", limit_per_root=6))
                    for sig in r_sigs:
                        sig.source = "trends_root_rising"
                    if r_sigs:
                        self._save_signals_run("discover_all:51_roots", r_sigs, {"roots": slice_roots})
                    all_signals.extend(r_sigs)
                    stage_counts["trends_51_roots"] = len(r_sigs)
            except Exception as exc:
                logger.warning("discover-all 51-roots failed: %s", exc)
                stage_counts["trends_51_roots"] = 0

        # 5. Coarse noise filter & deduplication (prioritize backlink / trends / publishers / roblox)
        src_prio = {
            "backlink_comment_radar": 0,
            "trends_root_rising": 1,
            "pubspy_publisher_cluster": 2,
            "pubspy_watcher": 3,
            "pubspy": 3,
            "roblox_trending": 4,
            "steam_trending": 5,
            "knowyourmeme_trending": 6,
            "sitemap_diff": 7,
            "trends_rss": 8,
        }
        all_signals.sort(key=lambda s: src_prio.get(s.source, 50))
        clean_signals: list[RawSignal] = []
        seen_kw: set[str] = set()
        dropped = 0
        for sig in all_signals:
            kw = re.sub(r"^(?:free|online|best)\s+", "", re.sub(r"\s+", " ", sig.keyword).strip(), flags=re.I).strip()
            if self._is_discovery_noise(kw, sig.source):
                dropped += 1
                continue
            norm = kw.lower()
            if norm in seen_kw:
                continue
            seen_kw.add(norm)
            clean_signals.append(RawSignal(
                keyword=kw,
                source=sig.source,
                site_type_hint=sig.site_type_hint,
                source_url=sig.source_url,
                discovered_at=sig.discovered_at,
                raw_meta=dict(sig.raw_meta or {}),
            ))

        # 6. Single Google Ads batch call (CNY->USD calibrated, 0 SerpAPI spend!)
        if clean_signals and GoogleAdsClient is not None:
            try:
                ads_client = GoogleAdsClient.from_config(self.config)
                if ads_client.is_configured():
                    from .collectors.google_ads_client import analyze_monthly_volumes

                    ads_resp = ads_client.fetch_historical_metrics([s.keyword for s in clean_signals], detect_currency=True)
                    by_kw = ads_resp.get("by_keyword") or {}
                    for sig in clean_signals:
                        row = by_kw.get(sig.keyword.lower())
                        if row:
                            avg_v = row.get("avg_monthly_searches")
                            st_v = analyze_monthly_volumes(list(row.get("monthly_search_volumes") or []), avg_monthly_searches=avg_v)
                            sig.raw_meta["avg_monthly_searches"] = avg_v
                            sig.raw_meta["latest_month_searches"] = st_v.get("latest_month_volume")
                            sig.raw_meta["low_top_of_page_bid_usd"] = row.get("low_top_of_page_bid_usd")
                            sig.raw_meta["high_top_of_page_bid_usd"] = row.get("high_top_of_page_bid_usd")
            except Exception as exc:
                logger.warning("discover-all Google Ads batch failed: %s", exc)

        # 7. Sync all clean enriched candidates to Google Sheets `找词雷达池`
        sheet_sync_res: dict[str, Any] | None = None
        if sync_sheet and clean_signals:
            client = self._sheets_client()
            if client is not None:
                try:
                    sheet_sync_res = client.sync_discovery_signals(clean_signals)
                except Exception as exc:
                    logger.warning("discover-all Google Sheets sync failed: %s", exc)
                    sheet_sync_res = {"error": str(exc)}

        by_source: dict[str, int] = {}
        for s in clean_signals:
            by_source[s.source] = by_source.get(s.source, 0) + 1

        return {
            "command": "discover-all",
            "stage_counts": stage_counts,
            "raw_total": len(all_signals),
            "dropped_noise": dropped,
            "clean_count": len(clean_signals),
            "by_source": by_source,
            "sheet_sync": sheet_sync_res,
            "sample_keywords": [s.keyword for s in clean_signals[:20]],
        }

    def fetch_domain_ratings(
        self,
        domains: list[str],
        use_cache: bool = True,
        version: str = "dr3",
    ) -> dict[str, Any]:
        """Fetch official Ahrefs free Domain Rating (0-100) for domains with SQLite caching."""
        from .collectors.ahrefs_dr_client import AHREFS_ATTRIBUTION, AhrefsDrClient

        with self._db_session() as db:
            client = AhrefsDrClient(
                api_key=self.config.ahrefs_api_key,
                db=db,
                timeout=self.config.http_timeout,
                user_agent=self.config.user_agent,
                version=version,
            )
            items = [client.fetch_domain_rating(d, use_cache=use_cache) for d in domains]
        return {
            "command": "dr",
            "version": version,
            "configured": bool(self.config.ahrefs_api_key),
            "attribution": AHREFS_ATTRIBUTION,
            "count": len(items),
            "items": items,
        }

    def check_domain_saturation(
        self,
        keyword: str,
        site_type: SiteType = "tool",
    ) -> dict[str, Any]:
        """Generate candidate/hyphen/typo domains for a keyword and check RDAP saturation."""
        kw = re.sub(r"\s+", " ", keyword).strip()
        if not kw:
            raise ValueError("Keyword must not be empty")
        if site_type not in VALID_SITE_TYPES:
            raise ValueError(f"Unsupported site_type: {site_type!r}")
        if RdapClient is None:
            raise RuntimeError("RdapClient is not available")

        core = extract_core_keyword(kw) or kw.lower()
        words = re.findall(r"[a-z0-9]+", core.lower())
        hyphenated = "-".join(words)[:26]
        typo_variants = generate_typo_variants(core, max_variants=6)

        base_domains = _build_domain_candidates(
            kw, site_type, trademark_risk=False, seeds=self.seeds
        )
        raw_domains: list[str] = list(base_domains)
        if hyphenated:
            for tld in (".com", ".io", ".org"):
                raw_domains.append(f"{hyphenated}{tld}")
        for tv in typo_variants:
            compact_tv = re.sub(r"[^a-z0-9]+", "", tv.lower())[:24]
            hyphen_tv = "-".join(re.findall(r"[a-z0-9]+", tv.lower()))[:26]
            if compact_tv:
                raw_domains.append(f"{compact_tv}.com")
            if hyphen_tv and hyphen_tv != compact_tv:
                raw_domains.append(f"{hyphen_tv}.com")

        disallowed = tuple(
            str(t).lower()
            for t in (self.seeds.get("disallowed_tlds") or (".xyz", ".top", ".online", ".site", ".icu", ".club", ".buzz"))
        )
        domains: list[str] = []
        seen: set[str] = set()
        for dom in raw_domains:
            d = dom.lower().strip(".")
            if not d or d in seen or any(d.endswith(bad) for bad in disallowed):
                continue
            seen.add(d)
            domains.append(d)
            if len(domains) >= 16:
                break

        client = RdapClient(timeout=self.config.http_timeout)
        rdap_res = client.check_domain_saturation(domains)
        ratio = rdap_res.get("saturation_ratio")
        return {
            "keyword": kw,
            "core_keyword": core,
            "site_type": site_type,
            "domains_checked": domains,
            "typo_variants": typo_variants,
            "saturation_warning": bool(ratio is not None and ratio >= 0.8),
            **rdap_res,
        }


def _summarize_gate_badges(gate_results: dict[str, dict[str, Any]]) -> str:
    if not gate_results:
        return "-"
    order = (
        ("gate1_timeliness", "G1"),
        ("gate2_volume", "G2"),
        ("gate3_board", "G3"),
        ("gate4_intent_gap", "G4"),
        ("gate5_monetization", "G5"),
        ("gate6_risk_resources", "G6"),
    )
    short = {"pass": "P", "caution": "C", "fail": "F", "unverified": "?"}
    bits = []
    for key, tag in order:
        st = str(gate_results.get(key, {}).get("status", "unverified"))
        bits.append(f"{tag}:{short.get(st, '?')}")
    return " ".join(bits)


def _render_scorecard_markdown(
    report_payload: dict[str, Any],
    candidates: list[KeywordScore],
    volumes_by_kw: dict[str, int | None] | None = None,
) -> str:
    lines = [
        "# Keyword Radar Daily Scorecard",
        "",
        f"- **Generated At**: {report_payload['generated_at']}",
        f"- **Filter Site Type**: `{report_payload['site_type']}`",
        f"- **Candidates Included**: {len(candidates)}",
        f"- **Site Briefs Exported**: {report_payload['eligible_briefs']}",
        "",
    ]

    if not candidates:
        lines.append("No candidates matched the report threshold.\n")
        return "\n".join(lines)

    lines.extend(
        [
            "| Keyword | Type | Tier | Score | Strategy | Gates | Stack | Demand | Vol/mo | Friendly | Monetize | KGR | Flags | Verdict | Top Domain |",
            "|---|---|---|---:|---|---|---|---:|---:|---:|---:|---:|---|---|---|",
        ]
    )
    vol_map = volumes_by_kw or {}
    for c in candidates:
        dom = c.domain_candidates[0] if c.domain_candidates else "-"
        tm = " (TM)" if c.trademark_risk else ""
        kgr_str = f"{c.kgr:.3f}" if c.kgr is not None else "-"
        vol = vol_map.get(_normalize_kw(c.keyword))
        vol_str = str(vol) if vol is not None else "-"
        flags: list[str] = []
        if c.giant_inner_opportunity:
            flags.append("giant-inner")
        flags.extend(c.trap_flags)
        flags_str = ", ".join(flags) if flags else "-"
        gates_str = _summarize_gate_badges(c.gate_results)
        lines.append(
            f"| {c.keyword}{tm} | {c.recommended_site_type} | **{c.priority_tier}** | "
            f"{c.total_score:.1f} | `{c.strategy_path}` | `{gates_str}` | `{c.build_stack}` | {c.demand_score:.1f} | {vol_str} | {c.new_site_friendly:.1f} | "
            f"{c.monetization_potential:.1f} | {kgr_str} | {flags_str} | `{c.verdict}` | `{dom}` |"
        )

    for c in candidates:
        lines.extend(["", f"### {c.keyword}", *evidence_lines(c)])

    backup_lines: list[str] = []
    for c in candidates:
        if c.typo_variants or c.multilingual_angles:
            langs = ", ".join(a.get("lang", "") for a in c.multilingual_angles if a.get("lang"))
            typos = ", ".join(f"`{t}`" for t in c.typo_variants[:4]) or "-"
            backup_lines.append(
                f"- **{c.keyword}** (`{c.strategy_path}`): typo backups [{typos}] | multilingual [{langs or '-'}]"
            )
    if backup_lines:
        lines.extend(["", "## Typo & Multilingual Backup Summary", *backup_lines])

    lines.extend(["", "## Domain Search Batches (`gefeisites:domain_search`)"])
    batches: list[list[str]] = report_payload.get("domain_batches", [])
    if batches:
        for idx, batch in enumerate(batches, start=1):
            lines.append(f"- Batch {idx} ({len(batch)}): " + ", ".join(f"`{d}`" for d in batch))
    else:
        lines.append("- None")

    lines.append("")
    return "\n".join(lines)
