"""Channel E: PubSpy new sites & AdSense prolific publisher clusters."""

from __future__ import annotations

from ..collectors.pubspy_watcher import PubSpyWatcher
from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "pubspy_publishers"
CHANNEL_NAME = "E-PubSpy新站与高产站长集群"


def run_pubspy_publishers(ctx: ChannelContext) -> ChannelResult:
    """Run Channel E: PubSpy recent new sites + AdSense publisher cluster expansion."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    signals: list[ChannelSignal] = []
    seen_kw: set[str] = set()

    pub_cfg = ctx.seeds.get("pubspy") if isinstance(ctx.seeds.get("pubspy"), dict) else {}
    base_url = str(pub_cfg.get("url") or "https://pubspy-domains.indiegolden.com/")
    watcher = PubSpyWatcher(
        url=base_url,
        timeout=ctx.config.http_timeout,
        user_agent=ctx.config.user_agent,
    )

    # 1. Recent PubSpy sites
    try:
        recent_sigs = watcher.collect(
            days=int(ctx.options.get("pubspy_days") or pub_cfg.get("days") or 30),
            min_traffic=int(pub_cfg.get("min_traffic") or 0),
            limit=int(ctx.options.get("pubspy_limit") or 30),
            probe_top=int(ctx.options.get("pubspy_probe_top") or 20),
        )
        for raw in recent_sigs:
            norm = raw.keyword.lower()
            if norm in seen_kw:
                continue
            seen_kw.add(norm)
            meta = dict(raw.raw_meta or {})
            traffic = int(meta.get("monthly_traffic") or 0)
            dom = str(meta.get("domain") or "")
            signals.append(ChannelSignal(
                keyword=raw.keyword,
                generic_term="",
                channel=CHANNEL_ID,
                source="pubspy_watcher",
                source_url=raw.source_url,
                evidence_text=f"PubSpy新站 {dom} (月流量={traffic}, 注册={meta.get('registered', '')})",
                heat_score=min(92, 65 + (15 if traffic >= 5000 else 8 if traffic >= 500 else 0)),
                heat_label=f"PubSpy新站 (月流{traffic})" if traffic else "PubSpy新站",
                site_type_hint=raw.site_type_hint,
                discovered_at=raw.discovered_at,
                raw_meta={**meta, "sub_channel": "E-PubSpy新站榜"},
            ))
    except Exception as exc:
        warnings.append(f"PubSpy recent: {type(exc).__name__}: {str(exc)[:100]}")

    # 2. Prolific publisher clusters
    try:
        cluster_sigs = watcher.find_prolific_publishers(
            days_active=int(pub_cfg.get("publisher_cluster_days") or 90),
            min_traffic_anchor=int(pub_cfg.get("publisher_min_traffic") or 5000),
            recent_days=int(ctx.options.get("publishers_days") or 14),
            limit=int(ctx.options.get("publishers_limit") or 25),
            probe_top=15,
        )
        for raw in cluster_sigs:
            norm = raw.keyword.lower()
            if norm in seen_kw:
                continue
            seen_kw.add(norm)
            meta = dict(raw.raw_meta or {})
            dom = str(meta.get("domain") or "")
            pub_id = str(meta.get("adsense_id") or meta.get("publisher_id") or "")
            signals.append(ChannelSignal(
                keyword=raw.keyword,
                generic_term="",
                channel=CHANNEL_ID,
                source="pubspy_publisher_cluster",
                source_url=raw.source_url,
                evidence_text=f"高产站长({pub_id})近期新站 {dom}",
                heat_score=76,
                heat_label=f"高产站长集群 ({pub_id[:16]})" if pub_id else "高产站长集群",
                site_type_hint=raw.site_type_hint,
                discovered_at=raw.discovered_at,
                raw_meta={**meta, "sub_channel": "E-AdSense高产站长集群"},
            ))
    except Exception as exc:
        warnings.append(f"PubSpy publisher clusters: {type(exc).__name__}: {str(exc)[:100]}")

    status = "ok" if (signals and not warnings) else ("partial" if signals else ("warn" if warnings else "ok"))
    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status=status,
        warnings=warnings,
    )
