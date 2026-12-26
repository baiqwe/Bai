"""Channel C: Active blog-comment backlink pool (merged 108+ URLs, homepage title/H1 + RDAP age)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..collectors.backlink_comment_radar import BacklinkCommentRadar
from ..models import RawSignal
from .base import ChannelContext, ChannelResult, ChannelSignal

CHANNEL_ID = "backlink_pool"
CHANNEL_NAME = "C-活跃博客评论外链池"

DEFAULT_BOT_BLOG_URLS = Path("/opt/data/home/.orca/bots/bot/data/active_blog_comment_urls.json")
DEFAULT_REPO_BLOG_URLS = Path(__file__).resolve().parent.parent.parent / "config" / "backlink_sources.json"


def load_merged_backlink_urls(*paths: Path) -> list[str]:
    """Load and deduplicate blog-comment URLs across multiple JSON configs."""
    merged: list[str] = []
    seen: set[str] = set()
    for p in paths:
        if not p or not p.exists():
            continue
        for url in BacklinkCommentRadar.load_source_urls(p):
            norm = url.strip()
            if norm and norm not in seen:
                seen.add(norm)
                merged.append(norm)
    return merged


def run_backlink_pool(ctx: ChannelContext) -> ChannelResult:
    """Run Channel C across all merged active blog-comment URLs (no 60-page cap)."""
    if ctx.offline:
        return ChannelResult(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, status="skipped")

    warnings: list[str] = []
    bot_urls_path = Path(ctx.options.get("bot_backlink_urls_path") or DEFAULT_BOT_BLOG_URLS)
    repo_urls_path = Path(ctx.options.get("repo_backlink_urls_path") or DEFAULT_REPO_BLOG_URLS)
    urls = load_merged_backlink_urls(bot_urls_path, repo_urls_path)

    if not urls:
        return ChannelResult(
            channel_id=CHANNEL_ID,
            channel_name=CHANNEL_NAME,
            status="warn",
            warnings=["No active blog-comment URLs found"],
        )

    max_pages = int(ctx.options.get("backlink_max_pages") or len(urls))
    probe_top = int(ctx.options.get("backlink_probe_top") or 30)
    max_age_days = int(ctx.options.get("backlink_max_age_days") or 365)
    limit = int(ctx.options.get("backlink_limit") or 40)

    radar = BacklinkCommentRadar(
        timeout=min(ctx.config.http_timeout, 10),
        max_workers=int(ctx.options.get("backlink_workers") or 12),
        user_agent=ctx.config.user_agent,
    )
    scan_res = radar.scan(
        urls,
        db=ctx.db,
        max_pages=max_pages,
        probe_top=probe_top,
        limit=limit,
        max_domain_age_days=max_age_days,
    )
    items = scan_res.get("items") or []

    if ctx.db is not None and items:
        raw_sigs = [
            RawSignal(
                keyword=it["keyword"],
                source="backlink_comment_radar",
                site_type_hint=it.get("site_type"),
                source_url=it.get("source_url") or "",
                discovered_at=ctx.now_utc.isoformat(),
                raw_meta={k: v for k, v in it.items() if k not in ("keyword", "site_type", "source", "source_url")},
            )
            for it in items
        ]
        try:
            ctx.db.save_signals_run("channel:backlink_pool", raw_sigs, {"total_urls": len(urls), "scanned": min(len(urls), max_pages)})
        except Exception as exc:
            warnings.append(f"DB save warning: {exc}")

    signals: list[ChannelSignal] = []
    for it in items:
        hits = int(it.get("hit_pages") or 1)
        dom = str(it.get("domain") or "")
        reg = str(it.get("registered") or "")
        age_days = it.get("domain_age_days")
        title = str(it.get("title") or "")
        heat = min(95, 60 + hits * 8 + (10 if age_days is not None and age_days <= 30 else 0))
        age_str = f", 建站{age_days}天" if age_days is not None else (f", 注册{reg}" if reg else "")
        signals.append(ChannelSignal(
            keyword=it["keyword"],
            generic_term="",
            channel=CHANNEL_ID,
            source="backlink_comment_radar",
            source_url=str(it.get("source_url") or f"https://{dom}/"),
            evidence_text=f"域名 {dom} 在 {hits} 个评论页留链{age_str}; 首页: {title[:70]}" if title else f"域名 {dom} 在 {hits} 个评论页留链{age_str}",
            heat_score=heat,
            heat_label=f"外链池命中 {hits} 页{age_str}",
            site_type_hint=it.get("site_type"),
            raw_meta={
                "sub_channel": "C-外链评论池",
                "domain": dom,
                "registered": reg,
                "domain_age_days": age_days,
                "hit_pages": hits,
                "title": title,
                "anchors": it.get("anchors") or [],
            },
        ))

    return ChannelResult(
        channel_id=CHANNEL_ID,
        channel_name=CHANNEL_NAME,
        signals=signals,
        status="ok" if not warnings else "partial",
        warnings=warnings,
        meta={"pool_urls": len(urls), "scanned_pages": min(len(urls), max_pages)},
    )
