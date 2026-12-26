"""Channel H: Google Trends US RSS + 51 tool-roots rising rotation + Google/YouTube autocomplete matrix."""

from __future__ import annotations

from ..collectors.serp_client import SerpClient
from ..collectors.trends_client import TrendsClient
from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "trends_roots"
CHANNEL_NAME = "H-趋势热榜与51词根拓词"


def run_trends_roots(ctx: ChannelContext) -> ChannelResult:
    """Run Channel H: Google Trends Daily RSS + 51-roots rotation + bounded autocomplete matrix."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    signals: list[ChannelSignal] = []
    seen_kw: set[str] = set()
    timeout = ctx.config.http_timeout
    tc = TrendsClient(serpapi_key=ctx.config.serpapi_key, timeout=timeout)

    # 1. Google Trends US Daily RSS (free, no SerpAPI cost)
    try:
        for raw in tc.fetch_rss_trending(geo="US"):
            norm = raw.keyword.lower()
            if norm in seen_kw:
                continue
            seen_kw.add(norm)
            traffic = str((raw.raw_meta or {}).get("approx_traffic") or "")
            signals.append(ChannelSignal(
                keyword=raw.keyword,
                generic_term="",
                channel=CHANNEL_ID,
                source="trends_rss",
                source_url=raw.source_url,
                evidence_text=f"Google Trends US 每日热搜 ({traffic})" if traffic else "Google Trends US 每日热搜",
                heat_score=74,
                heat_label=f"Trends热榜 ({traffic})" if traffic else "Trends热榜",
                site_type_hint=raw.site_type_hint,
                discovered_at=raw.discovered_at,
                raw_meta={**dict(raw.raw_meta), "sub_channel": "H-Trends每日热榜"},
            ))
    except Exception as exc:
        warnings.append(f"Trends RSS: {type(exc).__name__}: {str(exc)[:90]}")

    # 2. 51 tool-roots rotation via SerpAPI Google Trends rising (if serpapi_key configured)
    all_roots = list(ctx.seeds.get("tool_roots") or ctx.seeds.get("roots") or [])
    roots_limit = int(ctx.options.get("roots_limit") or 4)
    if all_roots and roots_limit > 0:
        day_idx = ctx.now_utc.timetuple().tm_yday
        start = (day_idx * roots_limit) % len(all_roots)
        slice_roots = [all_roots[(start + i) % len(all_roots)] for i in range(min(roots_limit, len(all_roots)))]

        if ctx.config.serpapi_key:
            try:
                for raw in tc.scan_roots_rising(slice_roots, geo="US", limit_per_root=5):
                    norm = raw.keyword.lower()
                    if norm in seen_kw:
                        continue
                    seen_kw.add(norm)
                    val = (raw.raw_meta or {}).get("value") or ""
                    signals.append(ChannelSignal(
                        keyword=raw.keyword,
                        generic_term="",
                        channel=CHANNEL_ID,
                        source="trends_root_rising",
                        source_url=raw.source_url,
                        evidence_text=f"51词根 '{(raw.raw_meta or {}).get('root', '')}' 上升词 ({val})",
                        heat_score=78,
                        heat_label=f"Trends 词根上升 ({val})" if val else "Trends 词根上升",
                        site_type_hint="tool",
                        discovered_at=raw.discovered_at,
                        raw_meta={**dict(raw.raw_meta), "sub_channel": "H-51词根上升词"},
                    ))
            except Exception as exc:
                warnings.append(f"Trends 51-roots: {type(exc).__name__}: {str(exc)[:90]}")
        else:
            warnings.append("Trends 51-roots skipped: SERPAPI_KEY not configured")

        # 3. Free Google/YouTube autocomplete matrix on a small bounded slice (max 2 roots)
        ac_limit = int(ctx.options.get("autocomplete_roots_limit") or 2)
        sc = SerpClient(timeout=min(timeout, 8), db=ctx.db)
        for root in slice_roots[:ac_limit]:
            try:
                g_sugs = sc.fetch_autocomplete(f"ai {root}", country="US", language="en")
                y_sugs = sc.fetch_youtube_autocomplete(f"ai {root}", country="US", language="en")
                for engine_key, sugs in (("google", g_sugs), ("youtube", y_sugs)):
                    for cand in sugs[:6]:
                        kw = str(cand).strip()
                        norm = kw.lower()
                        if not kw or norm in seen_kw:
                            continue
                        seen_kw.add(norm)
                        signals.append(ChannelSignal(
                            keyword=kw,
                            generic_term="",
                            channel=CHANNEL_ID,
                            source=f"autocomplete_{engine_key}",
                            source_url="",
                            evidence_text=f"{engine_key.title()} 搜索联想词根 '{root}'",
                            heat_score=64,
                            heat_label=f"{engine_key.title()} 联想拓词",
                            site_type_hint="tool",
                            raw_meta={"sub_channel": f"H-{engine_key.title()}联想", "root": root},
                        ))
            except Exception as exc:
                warnings.append(f"Autocomplete '{root}': {type(exc).__name__}: {str(exc)[:80]}")

    status = "ok" if (signals and not warnings) else ("partial" if signals else ("warn" if warnings else "ok"))
    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status=status,
        warnings=warnings,
    )
