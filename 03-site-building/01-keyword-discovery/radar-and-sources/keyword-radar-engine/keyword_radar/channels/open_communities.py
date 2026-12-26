"""Channel G: Games & Open Communities (Roblox, Steam, HN Show/Ask pain points, GitHub Trending & Recent AI)."""

from __future__ import annotations

from ..collectors.open_sources import OpenSourceCollector
from ..collectors.tech_feeds import TechFeedCollector
from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "open_communities"
CHANNEL_NAME = "G-游戏与开源社区痛点"


def run_open_communities(ctx: ChannelContext) -> ChannelResult:
    """Run Channel G: Roblox + Steam + HN Show/Ask + GitHub Trending/Recent AI."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    signals: list[ChannelSignal] = []
    seen_kw: set[str] = set()
    timeout = ctx.config.http_timeout
    ua = ctx.config.user_agent

    oc = OpenSourceCollector(timeout=timeout, user_agent=ua)
    tf = TechFeedCollector(timeout=timeout, user_agent=ua)

    jobs: list[tuple[str, str, callable, int]] = [
        ("roblox_trending", "G-Roblox飙升新游", lambda: oc.collect_roblox_trending(limit=20), 75),
        ("steam_trending", "G-Steam新热游戏", lambda: oc.collect_steam_trending(limit=20), 72),
        ("hn_show", "G-HN Show新品", lambda: oc.collect_hn_show(limit=20), 68),
        ("community_pain_point", "G-HN Ask痛点", lambda: oc.collect_community_requests(), 74),
        ("github_recent_ai", "G-GitHub新AI", lambda: oc.collect_github_recent_ai(limit=20), 68),
        ("github_trending", "G-GitHub趋势", lambda: tf.collect_github_trending(limit=15), 66),
    ]

    for src_id, sub_label, fn, base_heat in jobs:
        try:
            raw_list = fn()
        except Exception as exc:
            warnings.append(f"{src_id}: {type(exc).__name__}: {str(exc)[:90]}")
            continue
        for raw in raw_list:
            norm = raw.keyword.lower()
            if norm in seen_kw:
                continue
            seen_kw.add(norm)
            meta = dict(raw.raw_meta or {})
            players = int(meta.get("player_count") or 0)
            stars = int(meta.get("stars") or 0)
            heat = base_heat
            if players >= 5000:
                heat = min(92, base_heat + 12)
            elif stars >= 500:
                heat = min(88, base_heat + 10)
            ev = str(meta.get("demand_evidence") or meta.get("title") or meta.get("description") or raw.keyword)[:140]
            heat_lbl = f"Roblox 在线 {players}" if players else (f"GitHub {stars}★" if stars else sub_label)
            signals.append(ChannelSignal(
                keyword=raw.keyword,
                generic_term="",
                channel=CHANNEL_ID,
                source=raw.source or src_id,
                source_url=raw.source_url,
                evidence_text=ev,
                heat_score=heat,
                heat_label=heat_lbl,
                site_type_hint=raw.site_type_hint,
                discovered_at=raw.discovered_at,
                raw_meta={**meta, "sub_channel": sub_label},
            ))

    status = "ok" if (signals and not warnings) else ("partial" if signals else ("warn" if warnings else "ok"))
    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status=status,
        warnings=warnings,
    )
