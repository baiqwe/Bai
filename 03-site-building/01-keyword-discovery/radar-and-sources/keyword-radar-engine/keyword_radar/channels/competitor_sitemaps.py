"""Channel I: Competitor Sitemap Watcher & Combo-Loop SERP inner-page reverse lookup."""

from __future__ import annotations

from typing import Any

from ..collectors.combo_loop import ComboLoopCollector
from ..collectors.sitemap_watcher import SitemapWatcher
from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "competitor_sitemaps"
CHANNEL_NAME = "I-竞品Sitemap与同行内页套娃"


def _iter_enabled_sitemaps(seeds: dict[str, Any]) -> list[dict[str, Any]]:
    sites: list[dict[str, Any]] = []
    for stype in ("game", "tool", "guide"):
        section = seeds.get(stype)
        if not isinstance(section, dict):
            continue
        for entry in section.get("sitemaps") or []:
            if not isinstance(entry, dict):
                continue
            if entry.get("enabled", True) is False:
                continue
            if entry.get("url"):
                sites.append(entry)
    return sites


def run_competitor_sitemaps(ctx: ChannelContext) -> ChannelResult:
    """Run Channel I: working competitor sitemaps + optional combo-loop reverse lookup."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    signals: list[ChannelSignal] = []
    seen_kw: set[str] = set()

    sites = _iter_enabled_sitemaps(ctx.seeds)
    watcher = SitemapWatcher(timeout=ctx.config.http_timeout, user_agent=ctx.config.user_agent)
    per_site_limit = int(ctx.options.get("sitemap_per_site_limit") or 15)

    for site in sites:
        name = str(site.get("name") or site.get("url") or "")
        try:
            raw_list = watcher.collect([site], db=ctx.db)
        except Exception as exc:
            warnings.append(f"Sitemap {name}: {type(exc).__name__}: {str(exc)[:80]}")
            continue
        if not raw_list:
            warnings.append(f"Sitemap {name}: 0 new URLs (empty/blocked or unchanged)")
            continue
        for raw in raw_list[:per_site_limit]:
            norm = raw.keyword.lower()
            if norm in seen_kw:
                continue
            seen_kw.add(norm)
            obs = str((raw.raw_meta or {}).get("observation") or "Sitemap")
            signals.append(ChannelSignal(
                keyword=raw.keyword,
                generic_term="",
                channel=CHANNEL_ID,
                source="sitemap_watcher",
                source_url=raw.source_url,
                evidence_text=f"竞品 {name} Sitemap ({obs}): {raw.source_url}",
                heat_score=72 if "后续" in obs else 66,
                heat_label=f"Sitemap ({name})",
                site_type_hint=raw.site_type_hint,
                discovered_at=raw.discovered_at,
                raw_meta={**dict(raw.raw_meta), "sub_channel": f"I-Sitemap({name})"},
            ))

    # Optional Combo-Loop reverse lookup when explicitly enabled (consumes SerpAPI if configured)
    combo_domain = str(ctx.options.get("combo_loop_domain") or "").strip()
    if combo_domain and ctx.config.serpapi_key:
        try:
            combo = ComboLoopCollector(serpapi_key=ctx.config.serpapi_key, timeout=ctx.config.http_timeout)
            for raw in combo.collect_for_domain(combo_domain, limit=10):
                norm = raw.keyword.lower()
                if norm in seen_kw:
                    continue
                seen_kw.add(norm)
                signals.append(ChannelSignal(
                    keyword=raw.keyword,
                    generic_term="",
                    channel=CHANNEL_ID,
                    source="combo_loop",
                    source_url=raw.source_url,
                    evidence_text=f"同行域名 {combo_domain} 内页套娃反查",
                    heat_score=75,
                    heat_label=f"套娃反查 ({combo_domain})",
                    site_type_hint=raw.site_type_hint,
                    discovered_at=raw.discovered_at,
                    raw_meta={**dict(raw.raw_meta), "sub_channel": "I-同行套娃反查"},
                ))
        except Exception as exc:
            warnings.append(f"ComboLoop {combo_domain}: {type(exc).__name__}: {str(exc)[:80]}")

    status = "ok" if (signals and not warnings) else ("partial" if signals else ("warn" if warnings else "ok"))
    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status=status,
        warnings=warnings,
    )
