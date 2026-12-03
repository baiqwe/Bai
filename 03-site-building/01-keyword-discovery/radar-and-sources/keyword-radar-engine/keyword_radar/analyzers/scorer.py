"""Keyword scoring card aligned with GeFeiSites launch criteria."""

from __future__ import annotations

import re
from typing import Any, Literal

from ..collectors.google_ads_client import analyze_monthly_volumes
from ..models import (
    LOCKED_SLOT_DOMAINS as _LOCKED_SLOT_DOMAINS,
    MEGA_DOMAINS as _MEGA_DOMAINS,
    BuildStack,
    FreshnessType,
    GateStatus,
    KeywordScore,
    LandingRecommendation,
    PriorityTier,
    SerpItem,
    SerpSnapshot,
    SiteType,
    StrategyPath,
    TrendReport,
)
from .query_expander import (
    extract_core_keyword,
    generate_multilingual_angles,
    generate_small_expressions,
    generate_typo_variants,
)

FORMULA_WEIGHTS: dict[str, float] = {
    "demand_trend": 0.25,
    "competition_friendly": 0.30,
    "timeliness": 0.10,
    "delivery_cost": 0.15,
    "monetization": 0.10,
    "web_intent_fit": 0.05,
    "compliance_safety": 0.05,
}

_DEFAULT_TRADEMARK_WATCHLIST = (
    "openai",
    "chatgpt",
    "gpt",
    "sora",
    "anthropic",
    "claude",
    "google",
    "gemini",
    "meta",
    "llama",
    "midjourney",
    "runway",
    "stability",
    "stable diffusion",
    "elevenlabs",
    "suno",
    "udio",
    "cursor",
    "nintendo",
    "mario",
    "pokemon",
    "zelda",
    "roblox",
    "minecraft",
    "fortnite",
    "epic games",
    "valorant",
    "riot",
    "league of legends",
    "genshin",
    "hoyoverse",
    "steam",
    "sony",
    "playstation",
    "xbox",
    "microsoft",
    "apple",
    "adobe",
    "photoshop",
    "canva",
    "figma",
    "spotify",
    "tiktok",
    "youtube",
    "netflix",
    "disney",
    "lego",
    "nytimes",
    "wordle",
)

_DISALLOWED_TLDS = (".xyz", ".top", ".online", ".site", ".icu", ".club", ".buzz")
_PREFERRED_TLDS = (".com", ".org", ".net", ".io", ".app")


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return round(max(low, min(high, value)), 1)


def _root_domain(domain: str) -> str:
    parts = [p for p in domain.lower().strip().split(".") if p]
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return domain.lower().strip()


def _is_mega_domain(domain: str) -> bool:
    return _root_domain(domain) in _MEGA_DOMAINS or domain.lower() in _MEGA_DOMAINS


def _compute_kgr(serp: SerpSnapshot | None) -> float | None:
    if (
        serp is not None
        and serp.allintitle_count is not None
        and serp.allintitle_count > 0
        and serp.search_volume_us is not None
        and serp.search_volume_us > 0
    ):
        return round(serp.allintitle_count / serp.search_volume_us, 4)
    return None


def _detect_giant_inner_opportunity(serp: SerpSnapshot | None) -> bool:
    if serp is None or not serp.items:
        return False
    top5 = serp.items[:5]
    top10 = serp.items[:10]
    mega_inner = sum(
        1 for it in top5 if not it.is_homepage and _is_mega_domain(it.domain)
    )
    has_dedicated_homepage = any(
        it.is_homepage and it.is_dedicated_page for it in top10
    )
    return mega_inner >= 3 and not has_dedicated_homepage


def _detect_seasonal_trap(series_12m: list[int]) -> bool:
    try:
        from ..collectors.trends_client import TrendsClient

        detector = getattr(TrendsClient, "detect_seasonal_trap", None)
        if callable(detector):
            return bool(detector(series_12m))
    except Exception:
        pass
    if len(series_12m) < 4:
        return False
    peak = max(series_12m)
    if peak < 60:
        return False
    low_points = sum(1 for v in series_12m if v <= 15)
    if (low_points / len(series_12m)) < 0.75:
        return False
    non_top2 = sorted(series_12m)[:-2]
    if not non_top2:
        return False
    return (sum(non_top2) / len(non_top2)) <= 12.0


def _detect_low_monetization_anomaly(serp: SerpSnapshot | None) -> bool:
    return (
        serp is not None
        and serp.search_volume_us is not None
        and serp.search_volume_us >= 30_000
        and serp.cpc_usd is not None
        and serp.cpc_usd <= 0.01
        and serp.allintitle_count is not None
        and serp.allintitle_count < 20
    )


def _detect_trademark_risk(
    keyword: str,
    seeds: dict[str, Any] | None = None,
) -> list[str]:
    watchlist = (
        seeds.get("trademark_watchlist", _DEFAULT_TRADEMARK_WATCHLIST)
        if seeds
        else _DEFAULT_TRADEMARK_WATCHLIST
    )
    kw_low = keyword.lower()
    matched: list[str] = []
    for brand in watchlist:
        b = str(brand).strip().lower()
        if not b:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(b)}(?![a-z0-9])", kw_low):
            matched.append(b)
    return matched


def _infer_freshness(
    trend: TrendReport | None,
    serp: SerpSnapshot | None,
) -> FreshnessType:
    if trend is not None:
        if trend.is_new_term:
            return "new"
        if trend.is_resurgent:
            return "resurgent"
        if trend.series_12m:
            non_zero = sum(1 for v in trend.series_12m if v > 0)
            if non_zero >= max(4, len(trend.series_12m) // 2):
                return "evergreen"
        if trend.estimated_daily_searches is not None and trend.estimated_daily_searches > 0:
            return "evergreen"
    if serp is not None and serp.search_volume_us is not None and serp.search_volume_us > 0:
        return "evergreen"
    return "unknown"


def _build_domain_candidates(
    keyword: str,
    site_type: SiteType | Literal["reject"],
    trademark_risk: bool,
    seeds: dict[str, Any] | None = None,
) -> list[str]:
    if site_type == "reject":
        return []

    core = extract_core_keyword(keyword) or keyword.lower()
    words = re.findall(r"[a-z0-9]+", core.lower())
    if not words:
        return []

    compact = "".join(words)[:24]
    hyphenated = "-".join(words)[:26]
    disallowed = tuple(
        str(t).lower() for t in (seeds or {}).get("disallowed_tlds", _DISALLOWED_TLDS)
    )
    preferred = tuple(
        str(t).lower() for t in (seeds or {}).get("preferred_tlds", _PREFERRED_TLDS)
    )

    candidates: list[str] = []
    if site_type == "guide":
        # Prefer descriptive guide/wiki suffixes (and community phrasing if trademarked).
        stems = [f"{compact}guide", f"{compact}wiki", f"{compact}hub"]
        if not trademark_risk and len(compact) >= 5:
            stems.append(compact)
        if hyphenated != compact:
            stems.append(f"{hyphenated}-guide")
        for stem in stems:
            candidates.append(f"{stem}.com")
        candidates.extend([f"{compact}guide.org", f"{compact}wiki.net"])
    elif site_type == "tool":
        stems: list[str] = []
        if not trademark_risk:
            stems.append(compact)
        if not compact.endswith("tool"):
            stems.append(f"{compact}tool")
        if not compact.endswith("ai") and "ai" not in words:
            stems.append(f"{compact}ai")
        stems.append(f"use{compact}" if len(compact) <= 18 else f"{compact}hub")
        for stem in stems:
            for tld in (".com", ".io", ".app"):
                if tld in preferred:
                    candidates.append(f"{stem}{tld}")
        if hyphenated != compact and not trademark_risk:
            candidates.append(f"{hyphenated}.com")
    else:  # game
        stems = []
        if not trademark_risk:
            stems.append(compact)
        if not compact.endswith("game"):
            stems.append(f"{compact}game")
        stems.append(f"play{compact}" if len(compact) <= 18 else f"{compact}hub")
        for stem in stems:
            candidates.append(f"{stem}.com")
        candidates.extend([f"{compact}.io", f"{compact}play.net", f"{compact}hub.org"])

    cleaned: list[str] = []
    seen: set[str] = set()
    for dom in candidates:
        d = dom.lower().strip(".")
        if not d or any(d.endswith(bad) for bad in disallowed):
            continue
        if not any(d.endswith(good) for good in preferred):
            continue
        if d in seen:
            continue
        seen.add(d)
        cleaned.append(d)
    return cleaned[:8]


def _estimate_contestable_slots(items: list[SerpItem]) -> int | None:
    top10 = items[:10]
    if not top10:
        return None
    locked = 0
    for item in top10:
        rd = _root_domain(item.domain)
        if (
            rd in _LOCKED_SLOT_DOMAINS
            or item.domain.lower() in _LOCKED_SLOT_DOMAINS
            or rd.endswith((".gov", ".mil"))
        ):
            locked += 1
        elif (
            item.position <= 2
            and item.is_homepage
            and _is_mega_domain(item.domain)
            and (item.domain_age_days is None or item.domain_age_days > 365)
        ):
            locked += 1
    return max(0, len(top10) - locked)


_YMYL_FINANCE_GOV_CUES = (
    "annuity",
    "pension",
    "retirement",
    "fers",
    "csrs",
    "opm",
    "social security",
    "medicare",
    "medicaid",
    "irs ",
    "tax return",
    "tax bracket",
    "mortgage",
    "401k",
    "roth ira",
)


def _is_ymyl_gov_wall(keyword: str, serp: SerpSnapshot | None) -> bool:
    kw_low = f" {keyword.lower()} "
    has_ymyl_cue = any(cue in kw_low for cue in _YMYL_FINANCE_GOV_CUES)
    if not has_ymyl_cue or serp is None or not serp.items:
        return False
    top10 = serp.items[:10]
    gov_hits = sum(1 for it in top10 if _root_domain(it.domain).endswith((".gov", ".mil")))
    aged = [it.domain_age_days for it in top10 if it.domain_age_days is not None]
    all_old = len(aged) >= 5 and all(a > 730 for a in aged)
    return gov_hits >= 1 and (all_old or gov_hits >= 2)


def _score_demand(
    freshness: FreshnessType,
    trend: TrendReport | None,
    serp: SerpSnapshot | None,
    autocomplete: list[str],
    reasons: list[str],
    warnings: list[str],
    *,
    trap_flags: list[str] | None = None,
    state: dict[str, Any] | None = None,
) -> float:
    score = 40.0
    has_volume_signal = False
    post_peak_collapse = False
    ads_analysis = (
        analyze_monthly_volumes(
            list(serp.monthly_search_volumes or []),
            avg_monthly_searches=serp.search_volume_us,
        )
        if serp is not None and (serp.monthly_search_volumes or serp.search_volume_us is not None)
        else None
    )
    if ads_analysis and ads_analysis["is_post_peak_collapse"]:
        post_peak_collapse = True

    if freshness in ("new", "resurgent") and trend is not None:
        has_volume_signal = True
        score = 52.0 if freshness == "new" else 48.0

        # GeFei 7d slope check (>0 rising, ~0 flat, <0 falling)
        slope = trend.recent_7d_slope
        if slope >= 0.25:
            score += 22.0
            reasons.append(f"Strong 7-day upward trend slope ({slope:+.2f})")
        elif slope > 0.05:
            score += 14.0
            reasons.append(f"Positive 7-day trend slope ({slope:+.2f})")
        elif slope >= -0.03:
            score += 4.0
            warnings.append(f"7-day trend slope is flat ({slope:+.2f}); monitor momentum")
        elif trend.short_window_hot and trend.trend_stage == "declining":
            reasons.append(
                f"7-day slope ({slope:+.2f}) offset by active 24h/4h short_window_hot momentum"
            )
        else:
            score -= 14.0
            warnings.append(f"7-day trend slope is declining ({slope:+.2f}); peak may be passing")

        # Compare against 'gpts' benchmark (~5,000/day)
        ratio = trend.ratio_vs_gpts
        if ratio is not None:
            if ratio >= 1.0:
                score += 22.0
                reasons.append(f"High demand vs 'gpts' benchmark (ratio={ratio:.2f}x)")
            elif ratio >= 0.4:
                score += 15.0
                reasons.append(f"Solid demand vs 'gpts' benchmark (ratio={ratio:.2f}x)")
            elif ratio >= 0.15:
                score += 8.0
                reasons.append(f"Moderate early demand vs 'gpts' (ratio={ratio:.2f}x)")
            else:
                score -= 5.0
                warnings.append(f"Low demand relative to 'gpts' (ratio={ratio:.2f}x)")
        elif trend.estimated_daily_searches is not None:
            daily = trend.estimated_daily_searches
            if daily >= 5000:
                score += 22.0
            elif daily >= 1000:
                score += 15.0
            elif daily >= 300:
                score += 6.0
            else:
                score -= 6.0
            reasons.append(f"Estimated daily searches: ~{daily:,}/day")

        # 90-day lifecycle & stage signals (first seen age, 7d % change / from-zero, rising vs declining)
        if trend.started_from_zero_7d:
            score += 8.0
            reasons.append("Started from 0 in last 7 days (fresh breakout signal)")
        elif trend.pct_change_7d is not None:
            if trend.pct_change_7d >= 100.0:
                score += 6.0
                reasons.append(f"7-day surge: +{trend.pct_change_7d:.0f}%")
            elif trend.pct_change_7d <= -30.0 and not (
                trend.short_window_hot and trend.trend_stage == "declining"
            ):
                score -= 4.0
                warnings.append(f"7-day momentum cooling ({trend.pct_change_7d:+.0f}%)")

        if trend.trend_stage == "rising":
            score += 6.0
            reasons.append("Trend stage: rising (上升中)")
        elif trend.trend_stage == "declining":
            if trend.short_window_hot:
                score += 8.0
                reasons.append("24h/4h short_window_hot rescues declining 7d/90d trend (+8)")
            else:
                score -= 6.0
                warnings.append("Trend stage: declining after peak (回落中)")

        if trend.age_days is not None and trend.age_days <= 30:
            score += 4.0
            reasons.append(f"Recently emerged in Google Trends ({trend.age_days} days ago)")

    else:
        vol_monthly = serp.search_volume_us if serp is not None else None
        effective_vol = vol_monthly
        if (
            ads_analysis is not None
            and ads_analysis["latest_month_volume"] is not None
            and ads_analysis["is_post_peak_collapse"]
        ):
            effective_vol = ads_analysis["latest_month_volume"]
        daily_est = trend.estimated_daily_searches if trend is not None else None

        if effective_vol is not None and (vol_monthly is not None or effective_vol > 0):
            has_volume_signal = True
            if effective_vol >= 100_000:
                score = 92.0
            elif effective_vol >= 30_000:  # >= 1,000/day GeFei benchmark
                score = 84.0
            elif effective_vol >= 10_000:
                score = 76.0
            elif effective_vol >= 3_000:
                score = 62.0
            elif effective_vol >= 1_000:
                score = 50.0
            elif effective_vol >= 500:
                score = 38.0
            elif effective_vol > 0:
                score = 26.0
            else:
                score = 12.0
            if effective_vol != vol_monthly and vol_monthly is not None:
                reasons.append(
                    f"US latest monthly volume: {effective_vol:,} (12m avg {vol_monthly:,})"
                )
            else:
                reasons.append(
                    f"US monthly search volume: {effective_vol:,} (~{effective_vol // 30:,}/day)"
                )
            if effective_vol < 30_000 and freshness == "evergreen":
                warnings.append("Evergreen US volume is below GeFei's 1,000/day (~30k/mo) ideal threshold")
        elif daily_est is not None:
            has_volume_signal = True
            if daily_est >= 3000:
                score = 88.0
            elif daily_est >= 1000:
                score = 78.0
            elif daily_est >= 300:
                score = 60.0
            else:
                score = 35.0
            reasons.append(f"Estimated daily searches: ~{daily_est:,}/day")
        elif trend is not None and trend.ratio_vs_gpts is not None:
            has_volume_signal = True
            ratio = trend.ratio_vs_gpts
            score = 45.0 + min(45.0, ratio * 40.0)
            reasons.append(f"Trend benchmark ratio vs 'gpts': {ratio:.2f}x")
        elif trend is not None and trend.series_12m and max(trend.series_12m) > 0:
            has_volume_signal = True
            score = 44.0

        if trend is not None and trend.short_window_hot and trend.trend_stage == "declining":
            has_volume_signal = True
            score += 8.0
            reasons.append("24h/4h short_window_hot rescues declining 7d/90d trend (+8)")

    if ads_analysis is not None and ads_analysis["is_post_peak_collapse"]:
        peak = ads_analysis["peak_month_volume"] or 0
        latest = ads_analysis["latest_month_volume"] or 0
        drop_pct = ads_analysis["drop_from_peak_pct"]
        recent_pct = ads_analysis["recent_vs_earlier_pct"]
        if trap_flags is not None and "post_peak_collapse" not in trap_flags:
            trap_flags.append("post_peak_collapse")
        if drop_pct is not None and drop_pct <= -70.0:
            score = min(score - 24.0, 38.0)
            warnings.append(
                f"Post-peak collapse: 12m peak {peak:,} ({ads_analysis['peak_month_label']}) dropped {drop_pct:.0f}% to {latest:,}"
            )
        else:
            score -= 14.0
            warnings.append(
                f"Post-peak decay: recent 3m vs earlier months {recent_pct or drop_pct:+.0f}% (peak {peak:,} -> latest {latest:,})"
            )

    if autocomplete:
        ac_bonus = min(8.0, len(autocomplete) * 1.2)
        if not has_volume_signal:
            score += ac_bonus * 0.5
        else:
            score += ac_bonus * 0.5

    if not has_volume_signal:
        score = min(score, 28.0)
        warnings.append(
            "Demand unverified (missing planner volume & Google Trends evidence; capped <= 28)"
        )

    if state is not None:
        state["demand_verified"] = bool(has_volume_signal)
        state["post_peak_collapse"] = bool(post_peak_collapse)

    return _clamp(score)


def _score_new_site_friendly(
    freshness: FreshnessType,
    serp: SerpSnapshot | None,
    autocomplete: list[str],
    reasons: list[str],
    warnings: list[str],
    *,
    trend: TrendReport | None = None,
) -> float:
    serp_usable = (
        serp is not None
        and (serp.provider or "").lower() not in ("", "none", "unconfigured")
        and (
            bool(serp.items)
            or serp.keyword_difficulty is not None
            or serp.allintitle_count is not None
            or serp.weak_domain_homepages_count is not None
            or serp.domain_saturation_ratio is not None
            or serp.single_domain_plus_mega_inner
            or serp.top3_referring_domains_est is not None
            or serp.contestable_slots is not None
            or serp.weakest_competitor_dr is not None
            or serp.weakest_competitor_rd is not None
        )
    )

    if not serp_usable or serp is None:
        base = 55.0 if freshness == "new" else 48.0
        warnings.append("No SERP competition snapshot; new-site friendliness is unverified")
        return base

    score = 50.0

    # 1. Keyword Difficulty (GeFei / Semrush thresholds: <20 very easy, 20-39 easy, 40-59 medium, >=60 hard)
    kd = serp.keyword_difficulty
    if kd is not None:
        if kd < 20:
            score += 28.0
            reasons.append(f"Very low KD ({kd:.0f} < 20): strong opportunity for a new site")
        elif kd < 40:
            score += 18.0
            reasons.append(f"Easy KD ({kd:.0f} < 40): viable for a new site")
        else:
            is_recent = freshness == "new" or (
                trend is not None and trend.age_days is not None and trend.age_days <= 365
            )
            if kd < 60:
                penalty = 6.0
                kd_warn = f"Medium KD ({kd:.0f}): prefer small expressions or inner page first"
            else:
                penalty = 24.0
                kd_warn = f"High KD ({kd:.0f} >= 60): avoid head-on new site launch"
            if is_recent:
                penalty = round(penalty * 0.6, 1)
                reasons.append("New-term recency relief: <=12m emergence offsets raw KD")
            score -= penalty
            warnings.append(kd_warn)

    # 1b. Keyword Golden Ratio (KGR = allintitle / US monthly search volume)
    kgr = _compute_kgr(serp)
    if kgr is not None:
        if kgr < 0.25:
            score += 12.0
            reasons.append(f"Blue-ocean KGR (<0.25): {kgr:.4f}")
        elif kgr <= 1.0:
            score += 3.0
            reasons.append(f"Acceptable KGR (<=1.0): {kgr:.4f}")
        else:
            score -= 10.0
            warnings.append(f"High KGR (>1.0): many pages already target this keyword ({kgr:.4f})")

    # 2. Top-10 SERP structure (inner pages vs homepages, young domains, giant brand dominance, .gov/old walls)
    items = serp.items[:10]
    if items:
        n = len(items)
        inner_count = sum(1 for it in items if not it.is_homepage)
        inner_ratio = inner_count / n
        young_domains = sum(
            1 for it in items if it.domain_age_days is not None and it.domain_age_days <= 365
        )
        aged_days = [it.domain_age_days for it in items if it.domain_age_days is not None]
        all_old_board = len(aged_days) >= 5 and all(age > 730 for age in aged_days)
        gov_hits = sum(1 for it in items if _root_domain(it.domain).endswith((".gov", ".mil")))

        if inner_ratio >= 0.6 and not (all_old_board and (gov_hits >= 1 or min(aged_days) > 1460)):
            score += 14.0
            reasons.append(f"{inner_count}/{n} top SERP results are inner pages (beatable with dedicated site)")
        elif inner_ratio >= 0.3 and not (all_old_board and gov_hits >= 1):
            score += 6.0
        elif inner_ratio < 0.3:
            score -= 10.0
            warnings.append(f"SERP dominated by dedicated homepages ({n - inner_count}/{n})")

        if young_domains >= 2:
            score += 14.0
            reasons.append(f"{young_domains} young domains (<=1 yr) already rank in top 10")
        elif young_domains == 1:
            score += 8.0
            reasons.append("At least 1 young domain (<=1 yr) ranks in top 10")
        elif all_old_board and (gov_hits >= 1 or min(aged_days) > 1460):
            score -= 18.0
            warnings.append(
                f"Zero young domains (<=2 yr) across {len(aged_days)} Top-10 results (youngest ~{min(aged_days) // 365} yr): entrenched incumbent SERP"
            )

        domain_counts: dict[str, int] = {}
        mega_hits = 0
        for it in items:
            rd = _root_domain(it.domain)
            if rd:
                domain_counts[rd] = domain_counts.get(rd, 0) + 1
            if _is_mega_domain(it.domain):
                mega_hits += 1

        max_same_brand = max(domain_counts.values()) if domain_counts else 0
        if max_same_brand >= 4:
            score -= 15.0
            warnings.append(f"Single brand holds {max_same_brand}/{n} top SERP slots")
        if mega_hits >= 6:
            score -= 15.0
            warnings.append(f"Mega-authority domains occupy {mega_hits}/{n} top SERP positions")
        if gov_hits >= 2 or (gov_hits >= 1 and _root_domain(items[0].domain).endswith((".gov", ".mil"))):
            score -= 18.0
            warnings.append(
                f"Government/institutional domains (.gov/.mil) occupy {gov_hits}/{n} top SERP slots"
            )
        elif gov_hits == 1:
            score -= 10.0
            warnings.append("Government/institutional domain (.gov/.mil) ranks in Top 10")

        if _detect_giant_inner_opportunity(serp) and gov_hits == 0:
            score += 10.0
            reasons.append(
                "Giant inner-page opportunity: top results are big-site inner pages — beat with a focused homepage"
            )

    # 2b. Weakest Top-10 competitor DR/RD & remaining contestable seats
    weak_dr = serp.weakest_competitor_dr
    if weak_dr is not None:
        if weak_dr <= 15.0:
            score += 14.0
            reasons.append(f"Weakest Top-10 ranker is DR {weak_dr:.0f} (<=15): strong break-in opening")
        elif weak_dr <= 25.0:
            score += 8.0
            reasons.append(f"Weakest Top-10 ranker is DR {weak_dr:.0f} (<=25): viable break-in opening")
        elif weak_dr >= 45.0:
            score -= 18.0
            warnings.append(f"Even weakest Top-10 ranker is DR {weak_dr:.0f} (>=45): hard SERP floor")
        elif weak_dr >= 32.0:
            score -= 10.0
            warnings.append(f"Weakest Top-10 ranker already DR {weak_dr:.0f} (>=32)")

    weak_rd = serp.weakest_competitor_rd
    if weak_rd is not None:
        if weak_rd <= 20:
            score += 6.0
            reasons.append(f"Weakest Top-10 ranker has only ~{weak_rd} referring domains")
        elif weak_rd >= 100:
            score -= 10.0
            warnings.append(f"Weakest Top-10 ranker already holds ~{weak_rd} referring domains")

    # 3. Dedicated pages vs inner-page candidates count
    ded_cnt = serp.dedicated_pages_count
    inn_cnt = serp.inner_candidates_count
    if ded_cnt is not None and inn_cnt is not None:
        if ded_cnt <= 12 and inn_cnt >= 20:
            score += 10.0
            reasons.append(f"Low dedicated competition ({ded_cnt} dedicated vs {inn_cnt} inner candidates)")
        elif ded_cnt >= 20:
            score -= 8.0
            warnings.append(f"Many dedicated pages already exist ({ded_cnt} dedicated vs {inn_cnt} inner)")

    # 3b. GeFei Gate 3 board signals (weak domain homepages, counter-example lock, domain saturation)
    has_weak_homepages = (
        serp.weak_domain_homepages_count is not None and serp.weak_domain_homepages_count >= 1
    )
    if has_weak_homepages:
        score += 12.0
        reasons.append(
            f"Weak domain homepages appear in Top 20 ({serp.weak_domain_homepages_count}) alongside big-site inner pages (+12)"
        )

    if serp.single_domain_plus_mega_inner and not has_weak_homepages:
        score -= 10.0
        warnings.append(
            "Counter-example warning: single domain site + giant inner pages — may already be locked at domain level (-10)"
        )

    if serp.domain_saturation_ratio is not None and serp.domain_saturation_ratio >= 0.8:
        score -= 15.0
        warnings.append(
            f"Suffix/hyphen/typo domains largely swept ({serp.domain_saturation_ratio:.0%}); new-site window closing (-15)"
        )

    # 4. Long-tail / small-expression room
    ac_pool = autocomplete or serp.autocomplete or serp.related_searches
    if len(ac_pool) >= 4:
        score += 4.0

    # 5. Contestable slots in Top 10 (apply cap after adjustments)
    slots = (
        serp.contestable_slots
        if serp.contestable_slots is not None
        else (_estimate_contestable_slots(serp.items) if serp.items else None)
    )
    if slots is not None:
        if slots <= 4:
            score = min(score, 45.0)
            warnings.append(
                f"Contestable Top-10 slots <= 4 ({slots}/10 open after official/video/giant locks); board score capped <= 45"
            )
        elif slots <= 6:
            score -= 8.0
            warnings.append(f"Tight Top-10 board ({slots}/10 contestable slots remain)")
        elif slots >= 8:
            score += 6.0

    return _clamp(score)


def _score_monetization(
    keyword: str,
    site_type: SiteType | Literal["reject"],
    demand_score: float,
    reasons: list[str],
) -> float:
    if site_type == "reject":
        return 0.0

    kw_low = keyword.lower()
    if site_type == "tool":
        base = 76.0
        if any(
            w in kw_low
            for w in (
                "ai ",
                "generator",
                "converter",
                "editor",
                "upscaler",
                "remover",
                "api",
                "enhancer",
                "calculator",
                "annuity",
                "skp",
                "kmz",
            )
        ):
            base += 12.0
        if demand_score >= 70:
            base += 5.0
        reasons.append("Monetization: high-margin SaaS/credits or high-RPM AdSense potential (tool site)")
        return _clamp(base)

    if site_type == "game":
        base = 64.0
        if any(w in kw_low for w in ("multiplayer", "idle", "clicker", "puzzle", "io", "tycoon")):
            base += 8.0
        if demand_score >= 70:
            base += 6.0
        reasons.append("Monetization: high repeat-session AdSense/display ad potential (game site)")
        return _clamp(base)

    # guide
    base = 60.0
    if any(w in kw_low for w in ("codes", "tier list", "build", "wiki")):
        base += 8.0
    if demand_score >= 70:
        base += 6.0
    reasons.append("Monetization: AdSense + affiliate/cluster retention potential (guide site)")
    return _clamp(base)


def _score_web_intent_fit(
    site_type: SiteType,
    serp: SerpSnapshot | None,
    *,
    reasons: list[str] | None = None,
    warnings: list[str] | None = None,
    trap_flags: list[str] | None = None,
) -> float:
    if serp is None or not serp.items or (serp.provider or "").lower() in ("", "none", "unconfigured"):
        score = 72.0
    else:
        target_intent = {"game": "playable_game", "tool": "online_tool", "guide": "guide_wiki"}[site_type]
        items = serp.items[:10]
        matched = sum(1 for it in items if it.detected_intent == target_intent)
        bad = sum(1 for it in items if it.detected_intent in ("download_or_app", "video"))
        ratio = matched / len(items)
        score = 52.0 + ratio * 46.0 - (bad / len(items)) * 30.0

    if serp is not None and serp.unmet_intent_gap:
        score += 10.0
        if reasons is not None:
            reasons.append(
                "SERP mixes forums/videos/unrelated pages — user intent not yet well-served (+10)"
            )

    if serp is not None and serp.has_answer_box:
        score -= 25.0
        if trap_flags is not None and "zero_click_trap" not in trap_flags:
            trap_flags.append("zero_click_trap")
        if warnings is not None:
            warnings.append(
                "Zero-click trap: Google Answer Box / Knowledge Graph answers this directly on SERP"
            )
    return _clamp(score)


def _score_lifespan_expansion(
    freshness: FreshnessType,
    site_type: SiteType,
    autocomplete: list[str],
    serp: SerpSnapshot | None,
    *,
    trend: TrendReport | None = None,
    warnings: list[str] | None = None,
    trap_flags: list[str] | None = None,
) -> float:
    if freshness == "evergreen":
        base = 82.0
    elif freshness == "resurgent":
        base = 72.0
    elif freshness == "new":
        base = 68.0
    else:
        base = 62.0

    if site_type == "guide":
        base += 4.0
    ac_count = len(autocomplete) + (len(serp.related_searches) if serp else 0)
    if ac_count >= 5:
        base += 8.0
    elif ac_count >= 2:
        base += 4.0

    if trend is not None and trend.series_12m and _detect_seasonal_trap(trend.series_12m):
        base -= 30.0
        if trap_flags is not None and "seasonal_trap" not in trap_flags:
            trap_flags.append("seasonal_trap")
        if warnings is not None:
            warnings.append(
                "Seasonal spike trap: traffic concentrates in 1-2 months only"
            )
    return _clamp(base)


def assess_build_stack(
    keyword: str,
    site_type: SiteType | Literal["reject"],
    serp: SerpSnapshot | None = None,
) -> tuple[BuildStack, str]:
    """Determine technical implementation route independently of market opportunity score."""
    if site_type == "reject":
        return "external_custom", "Rejected keyword; no build stack recommended."

    kw_low = keyword.lower()

    # Cases GeFeiSites cannot handle natively (video upload/GPU inpainting, persistent multi-user UGC social, live crowd DB)
    if any(
        cue in kw_low
        for cue in (
            "video watermark",
            "video upscaler",
            "video eraser",
            "video dubbing",
            "video face swap",
        )
    ):
        return (
            "external_custom",
            "Requires video file upload & GPU video processing backend (not supported by GeFeiSites ai_tool_set); build with custom Next.js/Workers + GPU worker if priority score is high.",
        )

    if any(cue in kw_low for cue in ("deco my tree", "secret message link", "confession wall")):
        return (
            "external_custom",
            "Multi-user persistent social UGC links & moderation workflow fit a custom Next.js/DB stack better than single-screen GeFeiSites tools.",
        )

    if any(cue in kw_low for cue in ("skp to", "cad to", "dwg to", "paulstretch", "ffmpeg")):
        return (
            "gefei_partial",
            "Can run on GeFeiSites `site_tool_put` with client-side JS/WASM libraries (ensure zero COOP/COEP SharedArrayBuffer requirement), or use a custom Worker for very large files.",
        )

    if site_type == "guide" and any(cue in kw_low for cue in ("daily puzzle", "live map", "interactive map")):
        return (
            "gefei_partial",
            "Core guides & calculators run natively on GeFeiSites; daily puzzle rotation or interactive maps benefit from automated `data_put` JSON syncing.",
        )

    return (
        "gefei_native",
        f"Fully supported natively on GeFeiSites (`{site_type}` templates + `site_tool_put` / `ai_tool_set` / `game_upsert`).",
    )


def assess_delivery_cost(
    keyword: str,
    site_type: SiteType | Literal["reject"],
    *,
    build_stack: BuildStack | None = None,
) -> tuple[float, str]:
    """Estimate implementation & maintenance cost friendliness (0=hard/costly, 100=cheap/fast)."""
    if site_type == "reject":
        return 0.0, "Rejected keyword."

    kw_low = keyword.lower()
    if any(
        cue in kw_low
        for cue in (
            "video watermark",
            "video upscaler",
            "video eraser",
            "video dubbing",
            "video face swap",
        )
    ):
        return 30.0, "Heavy video upload + GPU processing pipeline raises delivery & infra cost"

    if any(
        cue in kw_low
        for cue in ("skp to", "dwg to", "cad to", "kmz", "step to", "blend to", "psd to", "stl to")
    ):
        return 35.0, "Proprietary 3D/CAD binary parsing & coordinate conversion carries high engineering/QA cost"

    if any(cue in kw_low for cue in ("deco my tree", "secret message link", "confession wall")):
        return 45.0, "Persistent social UGC database + spam moderation + seasonal traffic crunch"

    if any(cue in kw_low for cue in ("daily puzzle", "today answer", "daily riddle", "wordle")):
        return 50.0, "Requires continuous daily answer updates or scraping ops"

    if any(cue in kw_low for cue in ("paulstretch", "ffmpeg")):
        return 68.0, "Client-side WASM/WebAudio DSP engineering needed (no backend GPU cost)"

    if site_type == "tool":
        if any(cue in kw_low for cue in ("calculator", "annuity", "estimator", "mortgage", "tax", "ratio")):
            return 95.0, "Pure math/formula calculator: near-zero infra cost and high accuracy"
        if any(cue in kw_low for cue in ("converter", "generator", "checker", "formatter", "viewer", "parser")):
            return 82.0, "Client-side JS/SVG/canvas utility: low infra cost"
        if build_stack == "external_custom":
            return 42.0, "Requires external custom backend beyond native templates"
        if build_stack == "gefei_partial":
            return 65.0, "Needs custom client/WASM widget or data sync on top of native stack"
        return 78.0, "Standard online tool with low ongoing maintenance"

    if site_type == "guide":
        if any(cue in kw_low for cue in ("live map", "interactive map", "tracker")):
            return 65.0, "Interactive map or live data guide needs periodic dataset updates"
        return 82.0, "Static structured guide/wiki: fast build and minimal ongoing cost"

    # game
    if build_stack == "external_custom":
        return 45.0, "Custom multiplayer/server game runtime increases cost"
    return 68.0, "Browser web game with moderate asset/polish effort"


def _score_timeliness(
    freshness: FreshnessType,
    trend: TrendReport | None,
    serp: SerpSnapshot | None,
    warnings: list[str],
    *,
    post_peak_collapse: bool = False,
    lifespan_expansion: float | None = None,
) -> float:
    """Evaluate 10%-weight timeliness: active rising window vs mature plateau vs post-peak collapse."""
    if freshness == "new":
        base = 82.0
        if trend is not None:
            if trend.trend_stage == "rising" or trend.recent_7d_slope >= 0.15 or trend.started_from_zero_7d:
                base = 92.0
            elif trend.short_window_hot:
                base = 86.0
            elif trend.trend_stage == "declining":
                base = 52.0
    elif freshness == "resurgent":
        base = 76.0 if (trend and (trend.short_window_hot or trend.recent_7d_slope > 0)) else 56.0
    elif freshness == "evergreen":
        base = 72.0
    else:
        base = 55.0

    if post_peak_collapse:
        base = min(base, 25.0)
    elif trend is not None and trend.series_12m and _detect_seasonal_trap(trend.series_12m):
        base = min(base, 50.0)
    elif serp is not None and serp.monthly_search_volumes:
        ads_stats = analyze_monthly_volumes(
            list(serp.monthly_search_volumes or []),
            avg_monthly_searches=serp.search_volume_us,
        )
        if ads_stats["is_seasonal_spike"]:
            base = min(base, 48.0)
            warnings.append("Google Ads 12m curve shows narrow seasonal window")

    if lifespan_expansion is not None and base == 55.0 and not post_peak_collapse:
        base = (base + lifespan_expansion) / 2.0

    return _clamp(base)


def compute_weighted_score(
    *,
    demand_trend: float,
    competition_friendly: float,
    web_intent_fit: float,
    monetization: float,
    compliance_safety: float,
    timeliness: float | None = None,
    delivery_cost: float | None = None,
    lifespan_expansion: float | None = None,
) -> tuple[float, PriorityTier, dict[str, float]]:
    """Compute the 7-parameter calibrated site-building score (0-100)."""
    resolved_timeliness = (
        timeliness if timeliness is not None else (lifespan_expansion if lifespan_expansion is not None else 65.0)
    )
    resolved_delivery = delivery_cost if delivery_cost is not None else 75.0
    breakdown: dict[str, float] = {
        "demand_trend": _clamp(demand_trend),
        "competition_friendly": _clamp(competition_friendly),
        "timeliness": _clamp(resolved_timeliness),
        "delivery_cost": _clamp(resolved_delivery),
        "monetization": _clamp(monetization),
        "web_intent_fit": _clamp(web_intent_fit),
        "compliance_safety": _clamp(compliance_safety),
    }
    if lifespan_expansion is not None:
        breakdown["lifespan_expansion"] = _clamp(lifespan_expansion)

    total = sum(breakdown[k] * w for k, w in FORMULA_WEIGHTS.items())
    total_score = _clamp(total)
    if total_score >= 80.0:
        tier: PriorityTier = "S"
    elif total_score >= 68.0:
        tier = "A"
    elif total_score >= 52.0:
        tier = "B"
    else:
        tier = "C"
    return total_score, tier, breakdown


def _build_recommendation_summary(
    *,
    verdict: Literal["go_new_site", "inner_page_first", "watch", "reject"],
    freshness: FreshnessType,
    trend: TrendReport | None = None,
    first_seen_date: str = "",
    breakout_date: str = "",
    ratio_vs_gpts: float | None = None,
    trend_stage: str = "unknown",
    dedicated_pages: int | None = None,
    inner_candidates: int | None = None,
) -> tuple[LandingRecommendation, str]:
    if verdict == "reject":
        landing: LandingRecommendation = "reject"
        lead = "放弃"
    elif verdict == "go_new_site":
        landing = "new_site_homepage"
        lead = "新站首页"
    elif verdict == "inner_page_first":
        landing = "inner_page"
        lead = "建议内页"
    else:
        landing = "watch"
        lead = "观望"

    bits: list[str] = [lead]
    if freshness == "new":
        bits.append("新词")
    elif freshness == "resurgent":
        bits.append("二次爆火")
    elif freshness == "evergreen":
        bits.append("常青词")

    fs = first_seen_date or (trend.first_seen_date if trend else "")
    bo = breakout_date or (trend.breakout_date if trend else "")
    ratio = ratio_vs_gpts if ratio_vs_gpts is not None else (trend.ratio_vs_gpts if trend else None)
    stage = trend_stage if trend_stage != "unknown" else (trend.trend_stage if trend else "unknown")

    if fs:
        bits.append(f"出现于 {fs}")
    if bo:
        bits.append(f"爆发于 {bo}")
    if ratio is not None:
        bits.append(f"热度 GPTs×{ratio:.2f}")
    stage_zh = {"rising": "上升中", "peaking": "高位见顶", "declining": "回落中", "flat": "走平"}.get(stage)
    if stage_zh:
        bits.append(stage_zh)
    if dedicated_pages is not None and inner_candidates is not None:
        bits.append(f"专门页 {dedicated_pages} / 内页候选 {inner_candidates}")
    return landing, " · ".join(bits)


def determine_strategy_path(
    *,
    site_type: SiteType | Literal["reject"],
    gate_results: dict[str, dict[str, Any]],
    total_score: float,
    freshness: FreshnessType = "unknown",
    monetization: float = 0.0,
    age_days: int | None = None,
    short_window_hot: bool = False,
    trademark_risk: bool = False,
    can_rebrand_domain: bool = False,
    backlink_budget_usd: float | None = None,
) -> StrategyPath:
    """Select GeFei execution path based on the 6-gate verdict and personal constraints."""
    if site_type == "reject":
        return "reject"

    g1 = str(gate_results.get("gate1_timeliness", {}).get("status", "unverified"))
    g2 = str(gate_results.get("gate2_volume", {}).get("status", "unverified"))
    g3 = str(gate_results.get("gate3_board", {}).get("status", "unverified"))
    g4 = str(gate_results.get("gate4_intent_gap", {}).get("status", "unverified"))
    g6 = str(gate_results.get("gate6_risk_resources", {}).get("status", "unverified"))

    if (g3 == "fail" and g4 == "fail") or total_score < 52.0 or (g2 == "fail" and total_score < 60.0):
        return "reject"

    trademark_blocked = trademark_risk and not can_rebrand_domain
    if g3 == "fail" or g4 == "fail" or g6 == "fail" or trademark_blocked:
        return "inner_page_cluster"

    is_new_window = (
        g1 == "pass"
        or freshness in ("new", "resurgent")
        or short_window_hot
        or (age_days is not None and age_days <= 365)
    )
    if is_new_window and g3 in ("pass", "caution", "unverified") and g4 in ("pass", "caution"):
        return "new_term_fast_track"

    is_evergreen = freshness == "evergreen" or (age_days is not None and age_days > 365)
    if is_evergreen and site_type == "tool" and monetization >= 75.0:
        if backlink_budget_usd is not None and backlink_budget_usd >= 300.0:
            return "evergreen_backlink_grind"
        return "evergreen_ux_credits_grind"

    if is_evergreen and (
        (g3 == "pass" and (backlink_budget_usd is None or backlink_budget_usd >= 300.0))
        or (g3 == "caution" and backlink_budget_usd is not None and backlink_budget_usd >= 300.0)
    ):
        return "evergreen_backlink_grind"

    return "inner_page_cluster"


def evaluate_six_gates(
    keyword: str,
    site_type: SiteType | Literal["reject"],
    *,
    freshness: FreshnessType = "unknown",
    trend: TrendReport | None = None,
    serp: SerpSnapshot | None = None,
    total_score: float = 0.0,
    demand_score: float = 0.0,
    new_site_friendly: float = 0.0,
    web_intent_fit: float = 0.0,
    monetization: float = 0.0,
    compliance_safety: float = 95.0,
    trademark_risk: bool = False,
    can_rebrand_domain: bool = False,
    short_window_hot: bool | None = None,
    age_days: int | None = None,
    ratio_vs_gpts: float | None = None,
    search_volume_us: int | None = None,
    cpc_usd: float | None = None,
    weak_domain_homepages_count: int | None = None,
    single_domain_plus_mega_inner: bool | None = None,
    domain_saturation_ratio: float | None = None,
    top3_referring_domains_est: int | None = None,
    unmet_intent_gap: bool | None = None,
    giant_inner_opportunity: bool = False,
    trap_flags: list[str] | None = None,
    dev_hours: float | None = None,
    backlink_budget_usd: float | None = None,
    concurrent_sites: int | None = None,
    demand_verified: bool | None = None,
    post_peak_collapse: bool | None = None,
    contestable_slots: int | None = None,
    weakest_competitor_dr: float | None = None,
    weakest_competitor_rd: int | None = None,
) -> tuple[dict[str, dict[str, Any]], StrategyPath]:
    """Evaluate GeFei's 6 sequential launch gates and select the recommended strategy path."""
    resolved_short_hot = (
        short_window_hot
        if short_window_hot is not None
        else (trend.short_window_hot if trend is not None else False)
    )
    resolved_age_days = (
        age_days
        if age_days is not None
        else (trend.age_days if trend is not None else None)
    )
    resolved_ratio = (
        ratio_vs_gpts
        if ratio_vs_gpts is not None
        else (trend.ratio_vs_gpts if trend is not None else None)
    )
    resolved_volume = (
        search_volume_us
        if search_volume_us is not None
        else (serp.search_volume_us if serp is not None else None)
    )
    resolved_cpc = (
        cpc_usd
        if cpc_usd is not None
        else (serp.cpc_usd if serp is not None else None)
    )
    resolved_weak_hp = (
        weak_domain_homepages_count
        if weak_domain_homepages_count is not None
        else (serp.weak_domain_homepages_count if serp is not None else None)
    )
    resolved_single_plus_mega = (
        single_domain_plus_mega_inner
        if single_domain_plus_mega_inner is not None
        else (serp.single_domain_plus_mega_inner if serp is not None else False)
    )
    resolved_saturation = (
        domain_saturation_ratio
        if domain_saturation_ratio is not None
        else (serp.domain_saturation_ratio if serp is not None else None)
    )
    resolved_rd_est = (
        top3_referring_domains_est
        if top3_referring_domains_est is not None
        else (serp.top3_referring_domains_est if serp is not None else None)
    )
    resolved_unmet_gap = (
        unmet_intent_gap
        if unmet_intent_gap is not None
        else (serp.unmet_intent_gap if serp is not None else False)
    )
    resolved_contestable = (
        contestable_slots
        if contestable_slots is not None
        else (
            serp.contestable_slots
            if serp is not None and serp.contestable_slots is not None
            else (_estimate_contestable_slots(serp.items) if serp is not None and serp.items else None)
        )
    )
    resolved_weak_dr = (
        weakest_competitor_dr
        if weakest_competitor_dr is not None
        else (serp.weakest_competitor_dr if serp is not None else None)
    )
    resolved_weak_rd = (
        weakest_competitor_rd
        if weakest_competitor_rd is not None
        else (serp.weakest_competitor_rd if serp is not None else None)
    )
    resolved_traps = list(trap_flags or [])
    resolved_collapse = bool(
        post_peak_collapse
        if post_peak_collapse is not None
        else ("post_peak_collapse" in resolved_traps)
    )
    resolved_demand_verified = (
        demand_verified
        if demand_verified is not None
        else (
            (resolved_volume is not None and resolved_volume > 0)
            or (resolved_ratio is not None and resolved_ratio > 0)
            or (trend is not None and (trend.estimated_daily_searches is not None or trend.short_window_hot))
            or demand_score >= 35.0
        )
    )

    # Gate 1: Timeliness (时效性)
    is_new_window = (
        freshness in ("new", "resurgent")
        or (resolved_age_days is not None and resolved_age_days <= 365)
        or resolved_short_hot
    )
    if site_type == "reject":
        g1_status: GateStatus = "fail"
        g1_summary = "Rejected at classification stage; timeliness not applicable"
    elif is_new_window:
        g1_status = "pass"
        if resolved_short_hot and trend is not None and trend.trend_stage == "declining":
            g1_summary = "24h/4h short_window_hot rescues declining 7d/90d curve — active launch window"
        elif resolved_short_hot:
            g1_summary = "24h/4h short_window_hot active — fast-track launch window"
        elif freshness == "resurgent":
            g1_summary = "Resurgent trend wave — time-sensitive launch window"
        else:
            g1_summary = "New term (<=12m) — fast-track window before SERP board locks"
    elif freshness == "evergreen" or (resolved_age_days is not None and resolved_age_days > 365):
        g1_status = "caution"
        g1_summary = "Evergreen term >12m; requires backlink or UX/credits strategy"
    else:
        g1_status = "unverified"
        g1_summary = "Timeliness unverified (missing 12m/90d/24h trend history)"

    # Gate 2: Volume / Demand (搜索量与需求信号)
    is_new_term = (
        freshness == "new"
        or (resolved_age_days is not None and resolved_age_days <= 365)
        or resolved_short_hot
    )
    has_strong_trend = (
        (resolved_ratio is not None and resolved_ratio >= 0.3)
        or (trend is not None and trend.estimated_daily_searches is not None and trend.estimated_daily_searches >= 1000)
        or demand_score >= 60.0
    )
    if site_type == "reject":
        g2_status: GateStatus = "fail"
        g2_summary = "Rejected keyword"
    elif resolved_collapse:
        g2_status = "fail"
        g2_summary = "Post-peak 12m traffic collapse; historical spike no longer sustains search demand"
    elif is_new_term:
        if has_strong_trend or (resolved_volume is not None and resolved_volume >= 1000):
            g2_status = "pass"
            g2_summary = "Strong new-term search momentum; planner lag is normal"
        else:
            g2_status = "caution"
            g2_summary = "Low/unrecorded planner volume is normal for new terms; verify via recent posts/new domains"
    elif not resolved_demand_verified and demand_score < 35.0:
        g2_status = "fail"
        g2_summary = "Unverified/unrecorded planner volume without active Trends or new-keyword breakout"
    elif freshness == "evergreen" or (resolved_age_days is not None and resolved_age_days > 365):
        if resolved_volume is not None:
            if resolved_volume == 0 or (resolved_volume < 300 and demand_score < 30.0):
                g2_status = "fail"
                g2_summary = f"Confirmed near-zero demand ({resolved_volume:,}/mo) on old/evergreen term (>12m)"
            elif resolved_volume >= 30_000:
                g2_status = "pass"
                g2_summary = f"Strong evergreen US volume ({resolved_volume:,}/mo >= 1,000/day benchmark)"
            elif resolved_volume >= 10_000 or demand_score >= 60.0:
                g2_status = "pass"
                g2_summary = f"Healthy evergreen US volume ({resolved_volume:,}/mo)"
            elif resolved_volume >= 3_000 or demand_score >= 35.0:
                g2_status = "caution"
                g2_summary = f"Moderate evergreen US volume ({resolved_volume:,}/mo); validate long-tail cluster"
            else:
                g2_status = "fail"
                g2_summary = f"Insufficient confirmed demand ({resolved_volume:,}/mo) on mature >12m term"
        else:
            if demand_score >= 60.0:
                g2_status = "pass"
                g2_summary = f"Demand score ({demand_score:.1f}) confirms active search interest"
            elif demand_score < 25.0:
                g2_status = "fail"
                g2_summary = "Confirmed negligible demand on evergreen/old term"
            else:
                g2_status = "caution"
                g2_summary = "Planner volume unavailable for evergreen term; verify search demand before building"
    else:
        if demand_score >= 60.0 or (resolved_volume is not None and resolved_volume >= 3_000):
            g2_status = "pass"
            g2_summary = "Active demand signals detected"
        else:
            g2_status = "unverified"
            g2_summary = "Search volume and trend demand unverified"

    # Gate 3: SERP Board & Domain Saturation (看板与域名饱和度 - hardest gate)
    board_notes: list[str] = []
    g3_status: GateStatus = "unverified"
    has_weak_hp = resolved_weak_hp is not None and resolved_weak_hp >= 1
    ux_credits_viable = site_type == "tool" and monetization >= 75.0
    serp_items = serp.items[:10] if serp is not None else []
    has_young_in_serp = any(
        it.domain_age_days is not None and it.domain_age_days <= 365 for it in serp_items
    )

    if site_type == "reject":
        g3_status = "fail"
        board_notes.append("Keyword rejected by SERP intent check")
    else:
        has_hard_blocker = False
        has_caution = False

        if has_weak_hp:
            board_notes.append(
                "Weak domain homepages appear in Top 20 alongside big-site inner pages — strong new-domain signal"
            )
            g3_status = "pass"

        if resolved_single_plus_mega:
            board_notes.append(
                "Counter-example warning: single domain site + giant inner pages — may already be locked at domain level"
            )
            if not has_weak_hp and (
                new_site_friendly < 50.0 or (resolved_saturation is not None and resolved_saturation >= 0.8)
            ):
                has_hard_blocker = True
            else:
                has_caution = True

        if resolved_saturation is not None and resolved_saturation >= 0.8:
            board_notes.append("Suffix/hyphen/typo domains largely swept; new-site window closing")
            if not has_weak_hp or resolved_saturation >= 0.9:
                has_hard_blocker = True
            else:
                has_caution = True

        if resolved_rd_est is not None and resolved_rd_est >= 300:
            if backlink_budget_usd is not None and backlink_budget_usd < 500.0:
                if ux_credits_viable:
                    board_notes.append(
                        f"Top 3 require ~{resolved_rd_est} referring domains vs ${backlink_budget_usd:.0f} budget; viable via UX/credits path"
                    )
                    has_caution = True
                else:
                    board_notes.append(
                        f"Top 3 require ~{resolved_rd_est} referring domains and backlink budget (${backlink_budget_usd:.0f}) < $500"
                    )
                    if not has_weak_hp:
                        has_hard_blocker = True
                    else:
                        has_caution = True
            elif backlink_budget_usd is None and not has_weak_hp:
                board_notes.append(
                    f"Top 3 require ~{resolved_rd_est} referring domains; confirm backlink budget or UX/credits moat"
                )
                has_caution = True

        if resolved_contestable is not None:
            if resolved_contestable <= 4:
                board_notes.append(
                    f"Only {resolved_contestable}/10 contestable Top-10 slots remain (locked by official/video/giant platforms)"
                )
                if resolved_contestable <= 3 or resolved_weak_dr is None or resolved_weak_dr > 25.0:
                    has_hard_blocker = True
                else:
                    has_caution = True
            elif resolved_contestable <= 6:
                board_notes.append(f"Tight SERP board: {resolved_contestable}/10 contestable slots remain")
                has_caution = True

        if resolved_weak_dr is not None:
            if resolved_weak_dr >= 45.0 and not has_weak_hp:
                board_notes.append(
                    f"Even weakest Top-10 ranker holds DR {resolved_weak_dr:.0f} (>=45) — steep floor"
                )
                has_hard_blocker = True
            elif resolved_weak_dr >= 32.0 and not has_weak_hp:
                board_notes.append(
                    f"Weakest Top-10 ranker is DR {resolved_weak_dr:.0f} (moderate-high floor)"
                )
                has_caution = True
            elif resolved_weak_dr <= 25.0:
                board_notes.append(
                    f"Weakest Top-10 ranker is only DR {resolved_weak_dr:.0f}"
                    + (f" (~{resolved_weak_rd} RDs)" if resolved_weak_rd is not None else "")
                )

        if "ymyl_authority_wall" in resolved_traps:
            board_notes.append(
                "YMYL government/financial SERP (.gov/.mil + multi-year firms, 0 young sites) blocks new-site entry"
            )
            has_hard_blocker = True

        if has_hard_blocker:
            g3_status = "fail"
        elif has_caution:
            g3_status = "caution"
        elif has_weak_hp:
            g3_status = "pass"
        elif serp is not None and (serp.provider or "").lower() not in ("", "none", "unconfigured"):
            kd = serp.keyword_difficulty
            if giant_inner_opportunity or has_young_in_serp or new_site_friendly >= 65.0:
                g3_status = "pass"
                board_notes.append("SERP board shows young/weak competition or big-site inner pages")
            elif (kd is not None and kd >= 60.0 and not is_new_term) or new_site_friendly < 40.0:
                g3_status = "fail"
                board_notes.append("SERP board locked by high-authority / high-KD incumbents")
            else:
                g3_status = "caution"
                board_notes.append("Moderate SERP board competition; prefer small expressions or inner page")
        else:
            # Formula evaluation or offline scoring without live SERP snapshot
            if new_site_friendly >= 65.0:
                g3_status = "pass"
                board_notes.append(f"Competition friendliness ({new_site_friendly:.1f}) supports new domain entry")
            elif new_site_friendly >= 50.0 and serp is None and new_site_friendly not in (48.0, 55.0):
                g3_status = "caution"
                board_notes.append(f"Moderate competition friendliness ({new_site_friendly:.1f}); check SERP top 20 manually")
            elif new_site_friendly < 40.0:
                g3_status = "fail"
                board_notes.append(f"Low competition friendliness ({new_site_friendly:.1f})")
            else:
                g3_status = "unverified"
                board_notes.append("SERP top-20 board not yet verified")

    g3_summary = "; ".join(board_notes) if board_notes else "SERP board unverified"

    # Gate 4: Intent Gap (意图空白与体验差)
    if site_type == "reject" or "zero_click_trap" in resolved_traps or web_intent_fit < 40.0:
        g4_status: GateStatus = "fail"
        g4_summary = "Zero-click trap or app/video lock-in prevents web traffic capture"
    elif resolved_unmet_gap:
        g4_status = "pass"
        g4_summary = (
            "SERP mixes forums/videos/unrelated pages — user intent not yet well-served; "
            "opportunity to capture with dedicated experience"
        )
    elif web_intent_fit >= 70.0:
        g4_status = "pass"
        g4_summary = f"Strong web intent fit ({web_intent_fit:.1f}/100)"
    else:
        g4_status = "caution"
        g4_summary = f"Partial web intent fit ({web_intent_fit:.1f}/100); validate interactive web demand"

    # Gate 5: Monetization & Comfort Zone (变现潜力)
    if site_type == "reject":
        g5_status: GateStatus = "fail"
        g5_summary = "Rejected keyword"
    elif "low_monetization_anomaly" in resolved_traps:
        g5_status = "fail" if monetization < 45.0 else "caution"
        g5_summary = "Low monetization anomaly: high volume with near-zero CPC & supply; verify commercial intent"
    elif (resolved_cpc is not None and resolved_cpc >= 0.05) or monetization >= 65.0:
        g5_status = "pass"
        cpc_note = f", CPC=${resolved_cpc:.2f}" if resolved_cpc is not None else ""
        g5_summary = f"Viable indie monetization (monetization={monetization:.1f}{cpc_note})"
    elif monetization >= 45.0:
        g5_status = "caution"
        g5_summary = f"Modest monetization ({monetization:.1f}); keep build scope lean"
    else:
        g5_status = "fail"
        g5_summary = f"Weak monetization potential ({monetization:.1f})"

    # Gate 6: Risk & Personal Resource Constraints (合规/商标与个人资源边界)
    risk_notes: list[str] = []
    g6_status: GateStatus = "pass"
    if site_type == "reject":
        g6_status = "fail"
        risk_notes.append("Rejected keyword")
    else:
        if compliance_safety < 40.0 and not can_rebrand_domain:
            g6_status = "fail"
            risk_notes.append("Severe trademark/compliance risk without rebrand path")
        elif trademark_risk and not can_rebrand_domain:
            g6_status = "caution"
            risk_notes.append("Trademark risk: rebrand domain or test as inner page first")

        if concurrent_sites is not None and concurrent_sites >= 5:
            if g6_status == "pass":
                g6_status = "caution"
            risk_notes.append(f"Managing {concurrent_sites} concurrent sites stretches indie bandwidth")

        if dev_hours is not None and dev_hours < 8.0 and site_type == "tool":
            if g6_status == "pass":
                g6_status = "caution"
            risk_notes.append(f"Tight dev budget ({dev_hours:.1f}h) for interactive tool MVP")

        if (
            resolved_rd_est is not None
            and resolved_rd_est >= 300
            and backlink_budget_usd is not None
            and backlink_budget_usd < 300.0
        ):
            if g6_status == "pass":
                g6_status = "caution"
            risk_notes.append(
                f"Backlink budget (${backlink_budget_usd:.0f}) below top-3 RD estimate (~{resolved_rd_est})"
            )

    if not risk_notes:
        risk_notes.append("Clean trademark/compliance profile and within indie resource constraints")

    gate_results: dict[str, dict[str, Any]] = {
        "gate1_timeliness": {
            "status": g1_status,
            "label": "Gate 1: Timeliness (时效性)",
            "summary": g1_summary,
            "signals": {
                "freshness": freshness,
                "age_days": resolved_age_days,
                "short_window_hot": resolved_short_hot,
            },
        },
        "gate2_volume": {
            "status": g2_status,
            "label": "Gate 2: Search Volume (搜索需求)",
            "summary": g2_summary,
            "signals": {
                "search_volume_us": resolved_volume,
                "ratio_vs_gpts": resolved_ratio,
                "demand_score": demand_score,
            },
        },
        "gate3_board": {
            "status": g3_status,
            "label": "Gate 3: SERP Board & Saturation (看板与域名饱和度)",
            "summary": g3_summary,
            "signals": {
                "weak_domain_homepages_count": resolved_weak_hp,
                "single_domain_plus_mega_inner": resolved_single_plus_mega,
                "domain_saturation_ratio": resolved_saturation,
                "top3_referring_domains_est": resolved_rd_est,
                "new_site_friendly": new_site_friendly,
            },
        },
        "gate4_intent_gap": {
            "status": g4_status,
            "label": "Gate 4: Intent Gap (意图空白与体验差)",
            "summary": g4_summary,
            "signals": {
                "unmet_intent_gap": resolved_unmet_gap,
                "web_intent_fit": web_intent_fit,
            },
        },
        "gate5_monetization": {
            "status": g5_status,
            "label": "Gate 5: Monetization (变现潜力)",
            "summary": g5_summary,
            "signals": {
                "monetization": monetization,
                "cpc_usd": resolved_cpc,
            },
        },
        "gate6_risk_resources": {
            "status": g6_status,
            "label": "Gate 6: Risk & Resources (风险与个人资源)",
            "summary": "; ".join(risk_notes),
            "signals": {
                "trademark_risk": trademark_risk,
                "compliance_safety": compliance_safety,
                "dev_hours": dev_hours,
                "backlink_budget_usd": backlink_budget_usd,
                "concurrent_sites": concurrent_sites,
            },
        },
    }

    strategy_path = determine_strategy_path(
        site_type=site_type,
        gate_results=gate_results,
        total_score=total_score,
        freshness=freshness,
        monetization=monetization,
        age_days=resolved_age_days,
        short_window_hot=resolved_short_hot,
        trademark_risk=trademark_risk,
        can_rebrand_domain=can_rebrand_domain,
        backlink_budget_usd=backlink_budget_usd,
    )
    return gate_results, strategy_path


def evaluate_with_formula(
    keyword: str,
    site_type: SiteType,
    *,
    demand_trend: float,
    competition_friendly: float,
    web_intent_fit: float,
    monetization: float,
    compliance_safety: float,
    timeliness: float | None = None,
    delivery_cost: float | None = None,
    lifespan_expansion: float | None = None,
    freshness: FreshnessType = "unknown",
    build_stack: BuildStack | None = None,
    stack_reason: str = "",
    can_rebrand_domain: bool = False,
    first_seen_date: str = "",
    breakout_date: str = "",
    ratio_vs_gpts: float | None = None,
    trend_stage: str = "unknown",
    dedicated_pages: int | None = None,
    inner_candidates: int | None = None,
    reasons: list[str] | None = None,
    warnings: list[str] | None = None,
    seeds: dict[str, Any] | None = None,
    autocomplete: list[str] | None = None,
    kgr: float | None = None,
    allintitle_count: int | None = None,
    search_volume_us: int | None = None,
    monthly_search_volumes: list[dict[str, Any]] | None = None,
    demand_verified: bool | None = None,
    post_peak_collapse: bool | None = None,
    contestable_slots: int | None = None,
    weakest_competitor_dr: float | None = None,
    weakest_competitor_rd: int | None = None,
    giant_inner_opportunity: bool = False,
    trap_flags: list[str] | None = None,
    has_answer_box: bool = False,
    cpc_usd: float | None = None,
    series_12m: list[int] | None = None,
    age_days: int | None = None,
    short_window_hot: bool = False,
    weak_domain_homepages: int | None = None,
    single_domain_plus_mega_inner: bool = False,
    unmet_intent_gap: bool = False,
    domain_saturation_ratio: float | None = None,
    top3_referring_domains_est: int | None = None,
    dev_hours: float | None = None,
    backlink_budget_usd: float | None = None,
    concurrent_sites: int | None = None,
) -> KeywordScore:
    """Score a reviewed candidate using the calibrated 7-parameter weighted formula.

    Weights: D25 (demand verified), C30 (board contestability), T10 (timeliness),
    DC15 (delivery cost), M10 (monetization), I5 (web intent), S5 (compliance safety).
    """
    out_reasons = list(reasons or [])
    out_warnings = list(warnings or [])
    resolved_traps: list[str] = []
    for flag in trap_flags or []:
        if flag and flag not in resolved_traps:
            resolved_traps.append(str(flag))

    ads_stats = (
        analyze_monthly_volumes(
            list(monthly_search_volumes or []),
            avg_monthly_searches=search_volume_us,
        )
        if monthly_search_volumes
        else None
    )

    is_recent_new_signal = (
        freshness == "new"
        or (age_days is not None and age_days <= 365)
        or short_window_hot
        or (ratio_vs_gpts is not None and ratio_vs_gpts >= 0.3)
    )

    resolved_collapse = bool(post_peak_collapse) if post_peak_collapse is not None else False
    if not resolved_collapse and ads_stats is not None and ads_stats["is_post_peak_collapse"]:
        resolved_collapse = True
    if not resolved_collapse and series_12m and len(series_12m) >= 6:
        peak_val = max(series_12m)
        latest_val = series_12m[-1]
        if peak_val >= 500 and series_12m.index(peak_val) < len(series_12m) - 1 and latest_val <= max(1000, int(peak_val * 0.25)):
            resolved_collapse = True

    if demand_verified is not None:
        resolved_demand_verified = bool(demand_verified)
    elif ads_stats is not None:
        resolved_demand_verified = bool(ads_stats["demand_verified"])
    elif search_volume_us is not None:
        resolved_demand_verified = search_volume_us > 0
    elif is_recent_new_signal or (series_12m and max(series_12m) > 0):
        resolved_demand_verified = True
    else:
        resolved_demand_verified = True  # preserve explicit manual formula evaluations unless marked False

    adjusted_demand = float(demand_trend)
    if not resolved_demand_verified and not is_recent_new_signal:
        adjusted_demand = min(adjusted_demand, 28.0)
        out_warnings.append("Demand unverified (planner unrecorded without Trends evidence; demand capped <= 28)")

    if resolved_collapse:
        if "post_peak_collapse" not in resolved_traps:
            resolved_traps.append("post_peak_collapse")
        drop_pct = ads_stats["drop_from_peak_pct"] if ads_stats is not None else None
        if drop_pct is not None and drop_pct <= -70.0:
            adjusted_demand = min(adjusted_demand, 38.0)
            out_warnings.append(
                f"Post-peak collapse: 12m peak {ads_stats['peak_month_volume']:,} dropped {drop_pct:.0f}% to {ads_stats['latest_month_volume']:,}"
            )
        else:
            adjusted_demand = min(adjusted_demand, max(0.0, adjusted_demand - 15.0))
            out_warnings.append("Post-peak 12m demand decay detected")

    adjusted_comp = float(competition_friendly)
    if weakest_competitor_dr is not None and weakest_competitor_dr >= 45.0:
        adjusted_comp = min(adjusted_comp, 45.0)
        out_warnings.append(f"Even weakest Top-10 ranker holds DR {weakest_competitor_dr:.0f} (>=45)")
    if contestable_slots is not None and contestable_slots <= 4:
        adjusted_comp = min(adjusted_comp, 45.0)
        out_warnings.append(
            f"Only {contestable_slots}/10 contestable Top-10 slots remain; board score capped <= 45"
        )

    resolved_stack, auto_stack_reason = assess_build_stack(keyword, site_type)
    final_stack = build_stack or resolved_stack
    final_stack_reason = stack_reason or auto_stack_reason

    resolved_delivery = (
        float(delivery_cost)
        if delivery_cost is not None
        else assess_delivery_cost(keyword, site_type, build_stack=final_stack)[0]
    )

    if timeliness is not None:
        resolved_timeliness = float(timeliness)
    else:
        t_base = 55.0
        if freshness == "new" or (age_days is not None and age_days <= 365) or short_window_hot:
            t_base = 88.0 if (trend_stage == "rising" or short_window_hot) else 76.0
        elif freshness == "resurgent":
            t_base = 72.0 if short_window_hot else 56.0
        elif freshness == "evergreen":
            t_base = 72.0
        elif lifespan_expansion is not None:
            t_base = float(lifespan_expansion)
        if resolved_collapse:
            t_base = min(t_base, 25.0)
        elif series_12m and _detect_seasonal_trap(series_12m):
            t_base = min(t_base, 50.0)
        elif ads_stats is not None and ads_stats["is_seasonal_spike"]:
            t_base = min(t_base, 48.0)
        resolved_timeliness = t_base

    total_score, tier, breakdown = compute_weighted_score(
        demand_trend=adjusted_demand,
        competition_friendly=adjusted_comp,
        web_intent_fit=web_intent_fit,
        monetization=monetization,
        timeliness=resolved_timeliness,
        delivery_cost=resolved_delivery,
        lifespan_expansion=lifespan_expansion,
        compliance_safety=compliance_safety,
    )

    matched_brands = _detect_trademark_risk(keyword, seeds=seeds)
    trademark_risk = bool(matched_brands) or breakdown["compliance_safety"] < 55.0

    # Severe trademark + post-peak collapse (e.g., Pantone birth chart) must be rejected/capped
    if trademark_risk and not can_rebrand_domain and breakdown["compliance_safety"] < 40.0 and resolved_collapse:
        total_score = min(total_score, 44.0)
        tier = "C"

    out_reasons.append(
        f"Formula score={total_score}/100 (Tier {tier}): "
        f"D25={breakdown['demand_trend']}, C30={breakdown['competition_friendly']}, "
        f"T10={breakdown['timeliness']}, DC15={breakdown['delivery_cost']}, "
        f"M10={breakdown['monetization']}, I5={breakdown['web_intent_fit']}, S5={breakdown['compliance_safety']}"
    )

    resolved_kgr: float | None
    if kgr is not None:
        resolved_kgr = round(float(kgr), 4)
    elif (
        allintitle_count is not None
        and allintitle_count > 0
        and search_volume_us is not None
        and search_volume_us > 0
    ):
        resolved_kgr = round(allintitle_count / search_volume_us, 4)
    else:
        resolved_kgr = None

    if has_answer_box and "zero_click_trap" not in resolved_traps:
        resolved_traps.append("zero_click_trap")
        out_warnings.append(
            "Zero-click trap: Google Answer Box / Knowledge Graph answers this directly on SERP"
        )
    if (
        (series_12m and _detect_seasonal_trap(series_12m))
        or (ads_stats is not None and ads_stats["is_seasonal_spike"])
    ) and "seasonal_trap" not in resolved_traps:
        resolved_traps.append("seasonal_trap")
        out_warnings.append(
            "Seasonal spike trap: traffic concentrates in 1-2 months only"
        )
    if (
        search_volume_us is not None
        and search_volume_us >= 30_000
        and cpc_usd is not None
        and cpc_usd <= 0.01
        and allintitle_count is not None
        and allintitle_count < 20
        and "low_monetization_anomaly" not in resolved_traps
    ):
        resolved_traps.append("low_monetization_anomaly")
        out_warnings.append(
            "Anomalously high volume with near-zero CPC & supply; verify real commercial/user intent"
        )

    if trademark_risk and not can_rebrand_domain and breakdown["compliance_safety"] < 40.0:
        out_warnings.append("Compliance/trademark risk: rebrand domain or publish as inner page only.")

    weak_board_evidence = (
        (weak_domain_homepages is not None and weak_domain_homepages >= 1)
        or (weakest_competitor_dr is not None and weakest_competitor_dr <= 25.0)
    )
    rising_new_fast_track = (
        is_recent_new_signal
        and (trend_stage == "rising" or (ratio_vs_gpts is not None and ratio_vs_gpts >= 0.3) or short_window_hot)
        and weak_board_evidence
        and (contestable_slots is None or contestable_slots >= 5)
        and not resolved_collapse
        and not (trademark_risk and not can_rebrand_domain)
    )

    if total_score < 52.0 or (trademark_risk and not can_rebrand_domain and breakdown["compliance_safety"] < 40.0 and resolved_collapse):
        verdict: Literal["go_new_site", "inner_page_first", "watch", "reject"] = "reject"
    elif not resolved_demand_verified and not is_recent_new_signal and breakdown["demand_trend"] < 35.0:
        verdict = "watch" if total_score >= 52.0 else "reject"
    elif (contestable_slots is not None and contestable_slots <= 4 and total_score < 68.0):
        verdict = "watch" if "seasonal_trap" in resolved_traps else "inner_page_first"
    elif rising_new_fast_track and total_score >= 60.0:
        verdict = "go_new_site"
    elif total_score >= 68.0 and (not trademark_risk or can_rebrand_domain or breakdown["compliance_safety"] >= 45.0):
        verdict = "go_new_site"
    elif total_score >= 52.0:
        verdict = "inner_page_first" if breakdown["demand_trend"] >= 50.0 else "watch"
    else:
        verdict = "watch"

    core = extract_core_keyword(keyword)
    small_expressions = generate_small_expressions(core, site_type, autocomplete=autocomplete)
    typo_variants = generate_typo_variants(core)
    multilingual_angles = generate_multilingual_angles(core, site_type)
    domain_candidates = _build_domain_candidates(
        keyword, site_type, trademark_risk=trademark_risk, seeds=seeds
    )
    landing_rec, rec_summary = _build_recommendation_summary(
        verdict=verdict,
        freshness=freshness,
        first_seen_date=first_seen_date,
        breakout_date=breakout_date,
        ratio_vs_gpts=ratio_vs_gpts,
        trend_stage=trend_stage,
        dedicated_pages=dedicated_pages,
        inner_candidates=inner_candidates,
    )
    gate_results, strategy_path = evaluate_six_gates(
        keyword,
        site_type,
        freshness=freshness,
        total_score=total_score,
        demand_score=breakdown["demand_trend"],
        new_site_friendly=breakdown["competition_friendly"],
        web_intent_fit=breakdown["web_intent_fit"],
        monetization=breakdown["monetization"],
        compliance_safety=breakdown["compliance_safety"],
        trademark_risk=trademark_risk,
        can_rebrand_domain=can_rebrand_domain,
        short_window_hot=short_window_hot,
        age_days=age_days,
        ratio_vs_gpts=ratio_vs_gpts,
        search_volume_us=search_volume_us,
        cpc_usd=cpc_usd,
        weak_domain_homepages_count=weak_domain_homepages,
        single_domain_plus_mega_inner=single_domain_plus_mega_inner,
        domain_saturation_ratio=domain_saturation_ratio,
        top3_referring_domains_est=top3_referring_domains_est,
        unmet_intent_gap=unmet_intent_gap,
        giant_inner_opportunity=giant_inner_opportunity,
        trap_flags=resolved_traps,
        dev_hours=dev_hours,
        backlink_budget_usd=backlink_budget_usd,
        concurrent_sites=concurrent_sites,
        demand_verified=resolved_demand_verified,
        post_peak_collapse=resolved_collapse,
        contestable_slots=contestable_slots,
        weakest_competitor_dr=weakest_competitor_dr,
        weakest_competitor_rd=weakest_competitor_rd,
    )

    return KeywordScore(
        keyword=keyword,
        recommended_site_type=site_type,
        freshness=freshness,
        total_score=total_score,
        new_site_friendly=breakdown["competition_friendly"],
        demand_score=breakdown["demand_trend"],
        monetization_potential=breakdown["monetization"],
        verdict=verdict,
        reasons=out_reasons,
        warnings=out_warnings,
        trademark_risk=trademark_risk,
        small_expressions=small_expressions,
        domain_candidates=domain_candidates,
        score_breakdown=breakdown,
        priority_tier=tier,
        build_stack=final_stack,
        stack_reason=final_stack_reason,
        landing_recommendation=landing_rec,
        recommendation_summary=rec_summary,
        kgr=resolved_kgr,
        giant_inner_opportunity=giant_inner_opportunity,
        trap_flags=resolved_traps,
        gate_results=gate_results,
        strategy_path=strategy_path,
        typo_variants=typo_variants,
        multilingual_angles=multilingual_angles,
        demand_verified=resolved_demand_verified,
        post_peak_collapse=resolved_collapse,
        contestable_slots=contestable_slots,
        weakest_competitor_dr=weakest_competitor_dr,
        weakest_competitor_rd=weakest_competitor_rd,
        delivery_cost_score=resolved_delivery,
    )


def score_candidate(
    keyword: str,
    site_type: SiteType | Literal["reject"],
    trend: TrendReport | None,
    serp: SerpSnapshot | None,
    seeds: dict[str, Any] | None = None,
    autocomplete: list[str] | None = None,
) -> KeywordScore:
    """Evaluate a keyword candidate using the weighted site-building decision formula."""
    reasons: list[str] = []
    warnings: list[str] = []

    merged_ac: list[str] = []
    for src in (autocomplete or (), (serp.autocomplete if serp else ())):
        for item in src:
            if item and item not in merged_ac:
                merged_ac.append(item)

    matched_brands = _detect_trademark_risk(keyword, seeds=seeds)
    trademark_risk = bool(matched_brands)
    if trademark_risk:
        warnings.append(
            f"Trademark risk ({', '.join(matched_brands)}): avoid exact brand domains and monitor policy compliance"
        )

    freshness = _infer_freshness(trend, serp)
    kgr = _compute_kgr(serp)

    if site_type == "reject":
        gate_results, strategy_path = evaluate_six_gates(
            keyword,
            "reject",
            freshness=freshness,
            trend=trend,
            serp=serp,
            total_score=0.0,
            trademark_risk=trademark_risk,
        )
        return KeywordScore(
            keyword=keyword,
            recommended_site_type="reject",
            freshness=freshness,
            total_score=0.0,
            new_site_friendly=0.0,
            demand_score=0.0,
            monetization_potential=0.0,
            verdict="reject",
            reasons=["Rejected by SERP/keyword intent classification"],
            warnings=warnings,
            trademark_risk=trademark_risk,
            small_expressions=[],
            domain_candidates=[],
            score_breakdown={k: 0.0 for k in FORMULA_WEIGHTS},
            priority_tier="C",
            build_stack="external_custom",
            stack_reason="Rejected keyword; no build stack recommended.",
            kgr=kgr,
            giant_inner_opportunity=False,
            trap_flags=[],
            gate_results=gate_results,
            strategy_path=strategy_path,
            typo_variants=[],
            multilingual_angles=[],
        )

    trap_flags: list[str] = []
    giant_inner_opportunity = _detect_giant_inner_opportunity(serp)
    demand_state: dict[str, Any] = {}

    demand_score = _score_demand(
        freshness,
        trend,
        serp,
        merged_ac,
        reasons,
        warnings,
        trap_flags=trap_flags,
        state=demand_state,
    )
    demand_verified = bool(demand_state.get("demand_verified", False))
    post_peak_collapse = bool(demand_state.get("post_peak_collapse", False))

    new_site_friendly = _score_new_site_friendly(
        freshness, serp, merged_ac, reasons, warnings, trend=trend
    )
    monetization_potential = _score_monetization(keyword, site_type, demand_score, reasons)
    web_intent_fit = _score_web_intent_fit(
        site_type, serp, reasons=reasons, warnings=warnings, trap_flags=trap_flags
    )
    lifespan_expansion = _score_lifespan_expansion(
        freshness, site_type, merged_ac, serp, trend=trend, warnings=warnings, trap_flags=trap_flags
    )
    if _detect_low_monetization_anomaly(serp):
        if "low_monetization_anomaly" not in trap_flags:
            trap_flags.append("low_monetization_anomaly")
        warnings.append(
            "Anomalously high volume with near-zero CPC & supply; verify real commercial/user intent"
        )
    compliance_safety = 35.0 if trademark_risk else 95.0
    ymyl_gov_wall = _is_ymyl_gov_wall(keyword, serp)
    if ymyl_gov_wall:
        if "ymyl_authority_wall" not in trap_flags:
            trap_flags.append("ymyl_authority_wall")
        compliance_safety = min(compliance_safety, 55.0)
        warnings.append(
            "YMYL authority wall: .gov + multi-year regulated incumbents with zero young sites — unsuitable for standalone new site"
        )
    build_stack, stack_reason = assess_build_stack(keyword, site_type, serp=serp)
    delivery_cost, delivery_note = assess_delivery_cost(keyword, site_type, build_stack=build_stack)
    if delivery_cost < 55.0:
        warnings.append(f"Delivery cost risk ({delivery_cost:.0f}/100): {delivery_note}")
    timeliness_score = _score_timeliness(
        freshness,
        trend,
        serp,
        warnings,
        post_peak_collapse=post_peak_collapse,
        lifespan_expansion=lifespan_expansion,
    )

    contestable_slots = (
        serp.contestable_slots
        if serp is not None and serp.contestable_slots is not None
        else (_estimate_contestable_slots(serp.items) if serp is not None and serp.items else None)
    )
    weakest_dr = serp.weakest_competitor_dr if serp is not None else None
    weakest_rd = serp.weakest_competitor_rd if serp is not None else None

    total_score, tier, breakdown = compute_weighted_score(
        demand_trend=demand_score,
        competition_friendly=new_site_friendly,
        web_intent_fit=web_intent_fit,
        monetization=monetization_potential,
        timeliness=timeliness_score,
        delivery_cost=delivery_cost,
        lifespan_expansion=lifespan_expansion,
        compliance_safety=compliance_safety,
    )
    if trademark_risk and post_peak_collapse:
        total_score = min(total_score, 44.0)
        tier = "C"

    kd = serp.keyword_difficulty if serp is not None else None
    is_recent_new = freshness == "new" or (
        trend is not None and trend.age_days is not None and trend.age_days <= 365
    )

    # Verdict decision logic (decoupled from build_stack)
    weak_board_evidence = (
        (serp is not None and (serp.weak_domain_homepages_count or 0) >= 1)
        or (weakest_dr is not None and weakest_dr <= 25.0)
    )
    rising_new_fast_track = (
        is_recent_new
        and trend is not None
        and (trend.recent_7d_slope > 0 or trend.trend_stage == "rising" or (trend.ratio_vs_gpts or 0.0) >= 0.3 or trend.short_window_hot)
        and new_site_friendly >= 50.0
        and total_score >= 60.0
        and not (kd is not None and kd >= 60.0)
        and not post_peak_collapse
        and not trademark_risk
        and (contestable_slots is None or contestable_slots >= 5)
        and (weak_board_evidence or (trend.ratio_vs_gpts or 0.0) >= 0.3)
    )

    if total_score < 42.0 or (demand_score < 30.0 and freshness != "unknown" and not is_recent_new) or (trademark_risk and post_peak_collapse):
        verdict: Literal["go_new_site", "inner_page_first", "watch", "reject"] = "reject"
    elif not demand_verified and not is_recent_new and demand_score < 35.0:
        verdict = "watch" if total_score >= 52.0 else "reject"
    elif contestable_slots is not None and contestable_slots <= 4 and total_score < 68.0:
        verdict = "watch" if "seasonal_trap" in trap_flags else "inner_page_first"
    elif rising_new_fast_track:
        verdict = "go_new_site"
    elif (
        total_score >= 68.0
        and new_site_friendly >= 55.0
        and demand_score >= 55.0
        and not (kd is not None and kd >= 60.0)
        and not trademark_risk
        and not ymyl_gov_wall
    ):
        verdict = "go_new_site"
    elif total_score >= 52.0 and (
        new_site_friendly < 55.0
        or (kd is not None and kd >= 40.0)
        or trademark_risk
        or ymyl_gov_wall
        or demand_score >= 55.0
    ):
        verdict = "inner_page_first"
    else:
        verdict = "watch"

    core = extract_core_keyword(keyword)
    small_expressions = generate_small_expressions(
        core,
        site_type,
        autocomplete=merged_ac,
        related=serp.related_searches if serp else None,
    )
    typo_variants = generate_typo_variants(core)
    multilingual_angles = generate_multilingual_angles(core, site_type)
    domain_candidates = _build_domain_candidates(
        keyword, site_type, trademark_risk=trademark_risk, seeds=seeds
    )
    landing_rec, rec_summary = _build_recommendation_summary(
        verdict=verdict,
        freshness=freshness,
        trend=trend,
        dedicated_pages=serp.dedicated_pages_count if serp else None,
        inner_candidates=serp.inner_candidates_count if serp else None,
    )
    gate_results, strategy_path = evaluate_six_gates(
        keyword,
        site_type,
        freshness=freshness,
        trend=trend,
        serp=serp,
        total_score=total_score,
        demand_score=demand_score,
        new_site_friendly=new_site_friendly,
        web_intent_fit=web_intent_fit,
        monetization=monetization_potential,
        compliance_safety=compliance_safety,
        trademark_risk=trademark_risk,
        giant_inner_opportunity=giant_inner_opportunity,
        trap_flags=trap_flags,
        demand_verified=demand_verified,
        post_peak_collapse=post_peak_collapse,
        contestable_slots=contestable_slots,
        weakest_competitor_dr=weakest_dr,
        weakest_competitor_rd=weakest_rd,
    )

    return KeywordScore(
        keyword=keyword,
        recommended_site_type=site_type,
        freshness=freshness,
        total_score=total_score,
        new_site_friendly=new_site_friendly,
        demand_score=demand_score,
        monetization_potential=monetization_potential,
        verdict=verdict,
        reasons=reasons,
        warnings=warnings,
        trademark_risk=trademark_risk,
        small_expressions=small_expressions,
        domain_candidates=domain_candidates,
        score_breakdown=breakdown,
        priority_tier=tier,
        build_stack=build_stack,
        stack_reason=stack_reason,
        landing_recommendation=landing_rec,
        recommendation_summary=rec_summary,
        kgr=kgr,
        giant_inner_opportunity=giant_inner_opportunity,
        trap_flags=trap_flags,
        gate_results=gate_results,
        strategy_path=strategy_path,
        typo_variants=typo_variants,
        multilingual_angles=multilingual_angles,
        demand_verified=demand_verified,
        post_peak_collapse=post_peak_collapse,
        contestable_slots=contestable_slots,
        weakest_competitor_dr=weakest_dr,
        weakest_competitor_rd=weakest_rd,
        delivery_cost_score=delivery_cost,
    )
