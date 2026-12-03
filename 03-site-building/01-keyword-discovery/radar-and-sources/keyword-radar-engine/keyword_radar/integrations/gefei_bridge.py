"""Bridge from KeywordRadar scoring outputs to GeFeiSites MCP tools (`create_site`, `domain_search`)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..analyzers.query_expander import (
    extract_core_keyword,
    generate_multilingual_angles,
    generate_small_expressions,
    generate_typo_variants,
    generate_user_questions,
    suggest_inner_pages,
)
from ..research import evidence_lines, research_fields
from ..models import KeywordScore, SerpSnapshot, SiteBrief, SiteType, TrendReport

_DISALLOWED_TLDS = (".xyz", ".top", ".online", ".site", ".icu", ".club", ".buzz")

_SITE_TYPE_LABELS: dict[SiteType, str] = {
    "game": "小游戏站 (Playable Web Game)",
    "tool": "AI/在线工具站 (Online Tool)",
    "guide": "资讯攻略站 (Guide & Wiki)",
}

_TARGET_INTENTS: dict[SiteType, str] = {
    "game": "Instant playable browser game above the fold with zero download friction, fast controls, and replayable loop.",
    "tool": "Immediate interactive online tool workspace above the fold with clear sample presets, fast output, and zero sign-up wall.",
    "guide": "Scannable quick-answer summary, verified codes/tier/build tables, and step-by-step walkthrough with sticky navigation.",
}

_MONETIZATION_PLANS: dict[SiteType, str] = {
    "game": "Primary: Google AdSense / high-viewability display wrappers around gameplay & inter-level slots; Secondary: related-game internal loop & session retention.",
    "tool": "Primary: Freemium usage limits + Credits / Pro subscription via Stripe; Secondary: AdSense on free tier and API/batch export upgrades.",
    "guide": "Primary: Google AdSense display units inside high-intent tables & guides; Secondary: affiliate/partner referrals and topical inner-page cluster depth.",
}

_DESIGN_DIRECTIONS: dict[SiteType, str] = {
    "game": (
        "Dark arcade/playful canvas with high-contrast focal CTA, full-width playable game frame above the fold, "
        "keyboard/touch control badges, and compact related-games shelf below."
    ),
    "tool": (
        "Clean daylight SaaS workbench layout: split input/preview workspace above the fold, 1-click example presets, "
        "crisp monospace/sans typography, and zero clutter before first run."
    ),
    "guide": (
        "Editorial high-readability wiki layout: copy-ready status/code cards at top, sticky table of contents, "
        "sortable comparison tables, and clear 'Last Verified' freshness badge."
    ),
}


def _clean_tokens(text: str) -> set[str]:
    return {
        t
        for t in re.findall(r"[a-z0-9]+", text.lower())
        if len(t) >= 3 and t not in {"the", "and", "for", "with", "online", "free", "game", "tool", "guide"}
    }


def _find_overlapping_sites(
    keyword: str,
    existing_sites: list[dict[str, Any]] | None,
) -> list[str]:
    if not existing_sites:
        return []
    kw_tokens = _clean_tokens(keyword)
    if not kw_tokens:
        return []

    matches: list[str] = []
    for site in existing_sites:
        domain = str(site.get("domain") or site.get("url") or "").strip()
        name = str(site.get("name") or "").strip()
        brief = str(site.get("brief") or site.get("description") or "").strip()
        site_tokens = _clean_tokens(f"{domain} {name} {brief}")
        overlap = kw_tokens & site_tokens
        if overlap and (len(overlap) >= 2 or len(overlap) == len(kw_tokens)):
            label = domain or name or "existing-site"
            matches.append(f"{label} (shared: {', '.join(sorted(overlap))})")
    return matches


def _build_brand_name(core_keyword: str, site_type: SiteType) -> str:
    words = [w.capitalize() for w in re.findall(r"[a-z0-9]+", core_keyword)]
    base = " ".join(words) if words else "Nova"
    if site_type == "guide" and "guide" not in core_keyword.lower():
        return f"{base} Guide"
    if site_type == "tool" and not any(
        s in core_keyword.lower() for s in ("tool", "generator", "converter", "calculator", "maker", "editor")
    ):
        return f"{base} Studio"
    return base


def _summarize_serp_and_trend(
    score: KeywordScore,
    trend: TrendReport | None,
    serp: SerpSnapshot | None,
    overlapping_sites: list[str],
) -> str:
    parts: list[str] = [
        f"Verdict={score.verdict} (total={score.total_score}/100, demand={score.demand_score}, "
        f"new_site_friendly={score.new_site_friendly}, freshness={score.freshness})."
    ]
    if trend is not None:
        trend_bits = [f"7d_slope={trend.recent_7d_slope:+.2f}"]
        if trend.ratio_vs_gpts is not None:
            trend_bits.append(f"gpts_ratio={trend.ratio_vs_gpts:.2f}x")
        if trend.estimated_daily_searches is not None:
            trend_bits.append(f"est_daily={trend.estimated_daily_searches:,}/day")
        parts.append("Trend: " + ", ".join(trend_bits) + ".")

    if serp is not None and serp.items:
        n = len(serp.items[:10])
        inner = sum(1 for it in serp.items[:10] if not it.is_homepage)
        young = sum(
            1 for it in serp.items[:10] if it.domain_age_days is not None and it.domain_age_days <= 365
        )
        kd_txt = f"{serp.keyword_difficulty:.0f}" if serp.keyword_difficulty is not None else "n/a"
        vol_txt = f"{serp.search_volume_us:,}/mo" if serp.search_volume_us is not None else "n/a"
        parts.append(
            f"SERP: KD={kd_txt}, US_vol={vol_txt}, top-{n} inner_pages={inner}/{n}, young_domains={young}."
        )
    else:
        parts.append("SERP: unconfigured/unavailable snapshot.")

    if score.trademark_risk:
        parts.append("Trademark warning: potential brand overlap — avoid exact trademark domain.")
    if overlapping_sites:
        parts.append(
            "Existing-site overlap detected -> consider inner_page_first on: "
            + "; ".join(overlapping_sites)
        )
    return " ".join(parts)


def build_site_brief(
    score: KeywordScore,
    trend: TrendReport | None,
    serp: SerpSnapshot | None,
    existing_sites: list[dict[str, Any]] | None = None,
) -> SiteBrief:
    """Build a GeFeiSites-ready SiteBrief from a scored keyword candidate."""
    if score.recommended_site_type == "reject":
        raise ValueError(f"Cannot build SiteBrief for rejected keyword: {score.keyword!r}")

    site_type: SiteType = score.recommended_site_type
    core = extract_core_keyword(score.keyword) or score.keyword
    brand_name = _build_brand_name(core, site_type)

    small_expressions = list(score.small_expressions) or generate_small_expressions(
        core,
        site_type,
        autocomplete=serp.autocomplete if serp else None,
        related=serp.related_searches if serp else None,
    )
    typo_variants = list(score.typo_variants) or generate_typo_variants(core)
    multilingual_angles = list(score.multilingual_angles) or generate_multilingual_angles(core, site_type)
    user_questions = generate_user_questions(
        score.keyword,
        site_type,
        paa=serp.people_also_ask if serp else None,
    )
    inner_page_ideas = suggest_inner_pages(
        core,
        site_type,
        related=serp.related_searches if serp else None,
        rising=trend.related_rising if trend else None,
    )

    overlapping_sites = _find_overlapping_sites(score.keyword, existing_sites)
    serp_summary = _summarize_serp_and_trend(score, trend, serp, overlapping_sites)
    target_intent = _TARGET_INTENTS[site_type]
    monetization_plan = _MONETIZATION_PLANS[site_type]

    design_direction = _DESIGN_DIRECTIONS[site_type]
    if existing_sites:
        existing_names = [
            str(s.get("name") or s.get("domain") or "").strip()
            for s in existing_sites[:6]
            if s.get("name") or s.get("domain")
        ]
        if existing_names:
            design_direction += (
                f" Differentiate palette, typography, and brand personality clearly from existing portfolio sites "
                f"({', '.join(existing_names)})."
            )

    domains = list(score.domain_candidates)
    top_domain = domains[0] if domains else f"{re.sub(r'[^a-z0-9]+', '', core.lower())}.com"

    lines: list[str] = [
        f"# Site Brief: {brand_name}",
        "",
        f"- **Target Keyword**: `{score.keyword}` (core: `{core}`)",
        f"- **Site Type**: {_SITE_TYPE_LABELS[site_type]}",
        f"- **Verdict**: `{score.verdict}` | **Strategy Path**: `{score.strategy_path}` | **Tier**: `{score.priority_tier}` | **Total Score**: {score.total_score}/100 | **Freshness**: `{score.freshness}`",
        f"- **Build Stack**: `{score.build_stack}`" + (f" ({score.stack_reason})" if score.stack_reason else ""),
        f"- **Primary Domain Candidate**: `{top_domain}`",
        f"- **Other Domain Candidates**: {', '.join(f'`{d}`' for d in domains[1:]) or 'N/A'}",
        "",
        "## Search Intent & SERP Summary",
        target_intent,
        "",
        serp_summary,
        "",
    ]

    if score.gate_results:
        lines.append("## 6-Gate Judgment Summary")
        for gate_key, gate_info in score.gate_results.items():
            status = str(gate_info.get("status", "unverified"))
            label = str(gate_info.get("label") or gate_key)
            summary_txt = str(gate_info.get("summary") or "").strip()
            lines.append(f"- **{label}** [`{status}`]: {summary_txt}")
        lines.append("")

    if score.build_stack == "external_custom":
        lines.extend(
            [
                "> **Build Stack Note (`external_custom`)**: Opportunity score is evaluated independently of GeFeiSites capabilities. "
                "If prioritized for launch, build on a custom web stack (e.g. Next.js / Cloudflare Workers + external API/DB) rather than forcing into GeFeiSites.",
                "",
            ]
        )

    if overlapping_sites:
        lines.extend(
            [
                "> **Portfolio Overlap Notice (`inner_page_first` suggestion)**: Close-topic existing site(s) found: "
                + "; ".join(overlapping_sites)
                + ". Consider launching an inner page first to validate conversion before registering a new root domain.",
                "",
            ]
        )

    if score.warnings:
        lines.append("## Risk & Quality Warnings")
        for w in score.warnings:
            lines.append(f"- {w}")
        lines.append("")

    lines.extend(
        [
            "## TDH & Small Expressions (小表达 A B / A B C)",
            "Bake the core keyword + top small expressions into the initial Title, Description, and H1 so the new site can rank faster without changing TDH later:",
        ]
    )
    for expr in small_expressions[:8]:
        lines.append(f"- `{expr}`")
    lines.append("")

    if typo_variants:
        lines.append("## Typo & Spacing Backup Variants")
        lines.append(
            "Check domain availability and search demand for realistic typo/spacing backups when exact `.com`/`.io` is taken:"
        )
        for tv in typo_variants:
            lines.append(f"- `{tv}`")
        lines.append("")

    if multilingual_angles:
        lines.append("## Multilingual Expansion Angles (Native Local Research)")
        for angle in multilingual_angles:
            lang = angle.get("lang", "")
            market = angle.get("market", lang)
            note = angle.get("note", "")
            lines.append(f"- **`{lang}` ({market})**: {note}")
        lines.append("")

    lines.append("## Homepage User Questions (FAQPage Schema)")
    for q in user_questions:
        lines.append(f"- {q}")
    lines.append("")

    lines.append("## On-Topic Inner Page Cluster Ideas")
    for idea in inner_page_ideas:
        lines.append(f"- {idea}")
    lines.append("")

    lines.extend(
        [
            "## Monetization & Design Direction",
            f"- **Monetization**: {monetization_plan}",
            f"- **Design Direction**: {design_direction}",
        ]
    )

    lines.extend(["", "## 找词证据", *evidence_lines(score)])
    brief_markdown = "\n".join(lines).strip() + "\n"

    return SiteBrief(
        keyword=score.keyword,
        site_type=site_type,
        recommended_domains=domains,
        brand_name=brand_name,
        freshness=score.freshness,
        target_intent=target_intent,
        serp_summary=serp_summary,
        user_questions=user_questions,
        small_expressions=small_expressions,
        inner_page_ideas=inner_page_ideas,
        monetization_plan=monetization_plan,
        design_direction=design_direction,
        brief_markdown=brief_markdown,
        build_stack=score.build_stack,
        priority_tier=score.priority_tier,
        total_score=score.total_score,
        **research_fields(vars(score)),
    )


def prepare_domain_batch(
    scores: list[KeywordScore],
    batch_size: int = 20,
) -> list[list[str]]:
    """Collect and chunk clean domain candidates into batches for `gefeisites:domain_search`."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    unique_domains: list[str] = []
    seen: set[str] = set()
    for sc in scores:
        if sc.recommended_site_type == "reject":
            continue
        for dom in sc.domain_candidates:
            d = dom.strip().lower()
            if not d or any(d.endswith(bad) for bad in _DISALLOWED_TLDS):
                continue
            if d in seen:
                continue
            seen.add(d)
            unique_domains.append(d)

    return [
        unique_domains[i : i + batch_size]
        for i in range(0, len(unique_domains), batch_size)
    ]


def export_briefs_json_and_md(
    briefs: list[SiteBrief],
    output_dir: Path,
) -> tuple[Path, Path]:
    """Write SiteBrief objects to `site_briefs.json` and `site_briefs.md`."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    json_path = out / "site_briefs.json"
    md_path = out / "site_briefs.md"

    payload = [b.to_dict() for b in briefs]
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if briefs:
        md_sections = [b.brief_markdown.strip() for b in briefs]
        md_content = "\n\n---\n\n".join(md_sections) + "\n"
    else:
        md_content = "# Site Briefs\n\nNo eligible candidates matched the brief export criteria.\n"

    md_path.write_text(md_content, encoding="utf-8")
    return json_path, md_path
