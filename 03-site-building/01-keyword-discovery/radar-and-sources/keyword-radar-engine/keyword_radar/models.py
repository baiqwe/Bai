"""共享数据模型与接口契约（Codex 与 Antigravity 模块共用）。"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Literal

SiteType = Literal["game", "tool", "guide"]
FreshnessType = Literal["new", "resurgent", "evergreen", "unknown"]
PageIntent = Literal["playable_game", "online_tool", "guide_wiki", "download_or_app", "video", "mixed", "unknown"]
BuildStack = Literal["gefei_native", "gefei_partial", "external_custom"]
PriorityTier = Literal["S", "A", "B", "C"]
TrendStage = Literal["rising", "peaking", "declining", "flat", "unknown"]
LandingRecommendation = Literal["new_site_homepage", "inner_page", "watch", "reject"]
GateStatus = Literal["pass", "caution", "fail", "unverified"]
StrategyPath = Literal[
    "new_term_fast_track",
    "evergreen_backlink_grind",
    "evergreen_ux_credits_grind",
    "inner_page_cluster",
    "reject",
]

VALID_SITE_TYPES: tuple[SiteType, ...] = ("game", "tool", "guide")

MEGA_DOMAINS: frozenset[str] = frozenset(
    {
        "google.com",
        "youtube.com",
        "wikipedia.org",
        "reddit.com",
        "amazon.com",
        "microsoft.com",
        "apple.com",
        "adobe.com",
        "canva.com",
        "figma.com",
        "nytimes.com",
        "fandom.com",
        "ign.com",
        "github.com",
        "play.google.com",
        "apps.apple.com",
        "steampowered.com",
        "facebook.com",
        "instagram.com",
        "x.com",
        "twitter.com",
        "quora.com",
        "medium.com",
        "linkedin.com",
        "pinterest.com",
        "forbes.com",
        "wikihow.com",
        "stackoverflow.com",
        "stackexchange.com",
        "gamespot.com",
        "pcgamer.com",
    }
)

LOCKED_SLOT_DOMAINS: frozenset[str] = frozenset(
    {
        "youtube.com",
        "youtu.be",
        "reddit.com",
        "quora.com",
        "tiktok.com",
        "vimeo.com",
        "steampowered.com",
        "fandom.com",
        "roblox.com",
        "play.google.com",
        "apps.apple.com",
        "chromewebstore.google.com",
        "facebook.com",
        "instagram.com",
        "discord.com",
        "wikipedia.org",
    }
)


@dataclass
class RawSignal:
    """采集器产出的原始候选词信号。"""

    keyword: str
    source: str  # e.g. "sitemap_watcher", "github_trending", "huggingface", "trends_rss", "manual"
    site_type_hint: SiteType | None = None
    source_url: str = ""
    discovered_at: str = ""
    raw_meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TrendReport:
    """趋势与热度对比结果（对齐 GeFei 指南的 12 个月新老词判断与 7 天斜率）。"""

    keyword: str
    timeframe: str = "12m"
    recent_7d_slope: float = 0.0  # >0 上升, ~0 走平, <0 下降
    is_new_term: bool = False     # 过去半年内出现（前面贴着 0，近期起来）
    is_resurgent: bool = False    # 二次爆火
    ratio_vs_gpts: float | None = None  # 与基准词 'gpts'(约5000/天) 的相对比例
    estimated_daily_searches: int | None = None
    related_rising: list[str] = field(default_factory=list)
    series_12m: list[int] = field(default_factory=list)
    series_7d: list[int] = field(default_factory=list)
    provider: str = "none"
    first_seen_date: str = ""
    age_days: int | None = None
    breakout_date: str = ""
    pct_change_7d: float | None = None
    started_from_zero_7d: bool = False
    trend_stage: TrendStage = "unknown"
    series_90d: list[int] = field(default_factory=list)
    dates_90d: list[str] = field(default_factory=list)
    sparkline: str = ""
    slope_24h: float | None = None
    slope_4h: float | None = None
    short_window_hot: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SerpItem:
    """单条 SERP 搜索结果。"""

    position: int
    title: str
    url: str
    domain: str
    snippet: str = ""
    is_homepage: bool = False
    detected_intent: PageIntent = "unknown"
    domain_age_days: int | None = None
    is_dedicated_page: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SerpSnapshot:
    """某关键词 Google 搜索第一页快照。"""

    keyword: str
    country: str = "US"
    language: str = "en"
    items: list[SerpItem] = field(default_factory=list)
    autocomplete: list[str] = field(default_factory=list)
    related_searches: list[str] = field(default_factory=list)
    people_also_ask: list[str] = field(default_factory=list)
    search_volume_us: int | None = None
    keyword_difficulty: float | None = None
    provider: str = "none"
    fetched_at: str = ""
    dedicated_pages_count: int | None = None
    inner_candidates_count: int | None = None
    allintitle_count: int | None = None
    has_answer_box: bool = False
    cpc_usd: float | None = None
    top_n_fetched: int = 10
    weak_domain_homepages_count: int | None = None
    strong_domain_homepages_count: int | None = None
    unmet_intent_gap: bool = False
    single_domain_plus_mega_inner: bool = False
    domain_saturation_ratio: float | None = None
    top3_referring_domains_est: int | None = None
    contestable_slots: int | None = None
    weakest_competitor_dr: float | None = None
    weakest_competitor_rd: int | None = None
    close_variants: list[str] = field(default_factory=list)
    monthly_search_volumes: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return d


@dataclass
class KeywordScore:
    """立项评分卡输出。"""

    keyword: str
    recommended_site_type: SiteType | Literal["reject"]
    freshness: FreshnessType
    total_score: float  # 0~100
    new_site_friendly: float  # 0~100
    demand_score: float       # 0~100
    monetization_potential: float  # 0~100
    verdict: Literal["go_new_site", "inner_page_first", "watch", "reject"]
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    trademark_risk: bool = False
    small_expressions: list[str] = field(default_factory=list)  # 小表达 A B / A B C
    domain_candidates: list[str] = field(default_factory=list)
    score_breakdown: dict[str, float] = field(default_factory=dict)
    priority_tier: PriorityTier = "C"
    build_stack: BuildStack = "gefei_native"
    stack_reason: str = ""
    landing_recommendation: LandingRecommendation = "watch"
    recommendation_summary: str = ""
    kgr: float | None = None
    giant_inner_opportunity: bool = False
    trap_flags: list[str] = field(default_factory=list)
    gate_results: dict[str, dict[str, Any]] = field(default_factory=dict)
    strategy_path: StrategyPath = "inner_page_cluster"
    typo_variants: list[str] = field(default_factory=list)
    multilingual_angles: list[dict[str, str]] = field(default_factory=list)
    demand_verified: bool = False
    post_peak_collapse: bool = False
    contestable_slots: int | None = None
    weakest_competitor_dr: float | None = None
    weakest_competitor_rd: int | None = None
    delivery_cost_score: float | None = None
    discovery_method: str = ""
    demand_evidence: str = ""
    demand_source_url: str = ""
    ranking_tool_pages: list[dict[str, str]] = field(default_factory=list)
    serp_observation: str = ""
    missing_feature_gap: str = ""
    verified_gaps: list[str] = field(default_factory=list)
    unverified_assumptions: list[str] = field(default_factory=list)
    next_step_action: str = ""
    search_locale: str = "US/en"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class KeywordCandidate:
    """持久化与流水线流转的完整候选词对象。"""

    keyword: str
    normalized_keyword: str
    site_type: SiteType
    source: str
    status: Literal["new", "analyzed", "shortlisted", "rejected", "launched"] = "new"
    trend: TrendReport | None = None
    serp: SerpSnapshot | None = None
    score: KeywordScore | None = None
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SiteBrief:
    """可直接传给 GeFeiSites `create_site(brief=...)` 或建站 Agent 的站点简报。"""

    keyword: str
    site_type: SiteType
    recommended_domains: list[str]
    brand_name: str
    freshness: FreshnessType
    target_intent: str
    serp_summary: str
    user_questions: list[str]
    small_expressions: list[str]
    inner_page_ideas: list[str]
    monetization_plan: str
    design_direction: str
    brief_markdown: str
    build_stack: BuildStack = "gefei_native"
    priority_tier: PriorityTier = "B"
    total_score: float = 0.0
    discovery_method: str = ""
    demand_evidence: str = ""
    demand_source_url: str = ""
    ranking_tool_pages: list[dict[str, str]] = field(default_factory=list)
    serp_observation: str = ""
    missing_feature_gap: str = ""
    verified_gaps: list[str] = field(default_factory=list)
    unverified_assumptions: list[str] = field(default_factory=list)
    next_step_action: str = ""
    search_locale: str = "US/en"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
