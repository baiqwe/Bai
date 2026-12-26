"""Default channel registry assembling all 9 pluggable discovery channels (A~I)."""

from __future__ import annotations

from .ai_day0 import CHANNEL_ID as AI_DAY0_ID, CHANNEL_NAME as AI_DAY0_NAME, run_ai_day0
from .backlink_pool import CHANNEL_ID as BACKLINK_ID, CHANNEL_NAME as BACKLINK_NAME, run_backlink_pool
from .base import ChannelContext, ChannelRegistry, ChannelResult, ChannelSignal, ChannelSpec
from .competitor_sitemaps import CHANNEL_ID as SITEMAP_ID, CHANNEL_NAME as SITEMAP_NAME, run_competitor_sitemaps
from .directory_pool import CHANNEL_ID as DIR_ID, CHANNEL_NAME as DIR_NAME, run_directory_pool
from .new_site_radar import CHANNEL_ID as NSR_ID, CHANNEL_NAME as NSR_NAME, run_new_site_radar
from .open_communities import CHANNEL_ID as COMM_ID, CHANNEL_NAME as COMM_NAME, run_open_communities
from .pubspy_publishers import CHANNEL_ID as PUBSPY_ID, CHANNEL_NAME as PUBSPY_NAME, run_pubspy_publishers
from .trends_roots import CHANNEL_ID as TRENDS_ID, CHANNEL_NAME as TRENDS_NAME, run_trends_roots
from .viral_effects import CHANNEL_ID as VIRAL_ID, CHANNEL_NAME as VIRAL_NAME, run_viral_effects


def build_default_registry() -> ChannelRegistry:
    """Create and populate the default 9-channel discovery registry."""
    reg = ChannelRegistry()
    reg.register(ChannelSpec(
        channel_id=AI_DAY0_ID,
        display_name=AI_DAY0_NAME,
        description="TestingCatalog RSS + fal.ai + OpenRouter + Hugging Face + 本地AI情报归档",
        runner=run_ai_day0,
        order=10,
    ))
    reg.register(ChannelSpec(
        channel_id=VIRAL_ID,
        display_name=VIRAL_NAME,
        description="MakeViral.ai 病毒视频特效 + KnowYourMeme Trending (Google News RSS)",
        runner=run_viral_effects,
        order=20,
    ))
    reg.register(ChannelSpec(
        channel_id=BACKLINK_ID,
        display_name=BACKLINK_NAME,
        description="108+ 活跃博客评论外链池并发抽取 + 首页 title/H1 + RDAP 域龄过滤",
        runner=run_backlink_pool,
        order=30,
    ))
    reg.register(ChannelSpec(
        channel_id=DIR_ID,
        display_name=DIR_NAME,
        description="600+ 外链目录池高敏 AI/工具目录新上架产品巡检",
        runner=run_directory_pool,
        order=40,
    ))
    reg.register(ChannelSpec(
        channel_id=PUBSPY_ID,
        display_name=PUBSPY_NAME,
        description="PubSpy 近期新站 + AdSense 高产站长集群顺藤摸瓜",
        runner=run_pubspy_publishers,
        order=50,
    ))
    reg.register(ChannelSpec(
        channel_id=NSR_ID,
        display_name=NSR_NAME,
        description="New Site Radar (newsiteradar.app) 合规采集与 site-data 校验",
        runner=run_new_site_radar,
        order=60,
    ))
    reg.register(ChannelSpec(
        channel_id=COMM_ID,
        display_name=COMM_NAME,
        description="Roblox 飙升 + Steam 热销 + HN Show/Ask 痛点 + GitHub 新AI",
        runner=run_open_communities,
        order=70,
    ))
    reg.register(ChannelSpec(
        channel_id=TRENDS_ID,
        display_name=TRENDS_NAME,
        description="Google Trends US 热榜 + 51 工具词根上升词 + 搜索联想矩阵",
        runner=run_trends_roots,
        order=80,
    ))
    reg.register(ChannelSpec(
        channel_id=SITEMAP_ID,
        display_name=SITEMAP_NAME,
        description="竞品可用 Sitemap 增量监控 + 同行内页套娃反推",
        runner=run_competitor_sitemaps,
        order=90,
    ))
    return reg


__all__ = [
    "ChannelContext",
    "ChannelRegistry",
    "ChannelResult",
    "ChannelSignal",
    "ChannelSpec",
    "build_default_registry",
]
