"""26-Dimension + 4-Veto Keyword Audit Agent (0-5 scale, 5 weighted layers).

Implements the exact CSV-driven scorecard (`config/audit_scorecard_26d.csv`):
- 4 Hard Veto rules (V1..V4) evaluated BEFORE weighted scoring.
- 5 weighted layers: Demand 25%, Competition 30%, Fulfillment 25%, Monetization 10%, Time & Risk 10%.
- 0-5 per-dimension scale: 0 = fail, 3 = pass, 5 = strong advantage; thresholds: >=3.2 go, 2.5-3.2 research/practice, <2.5 no-go.
- Mandatory non-omittable fields: #12 weakest competitor, #13 behavior beatability, #14 contestable slots.
- Hard constraint on #24: never infer pricing model from CPC; unread pricing pages strictly report "待调研".
"""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
import io
from pathlib import Path
import re
from typing import Any, Literal
from urllib import request
from urllib.parse import urljoin

from ..collectors.google_ads_client import analyze_monthly_volumes
from ..models import LOCKED_SLOT_DOMAINS, MEGA_DOMAINS, SerpSnapshot, SiteType
from .scorer import _detect_trademark_risk, assess_delivery_cost

AuditLayer = Literal["demand", "competition", "fulfillment", "monetization", "time_risk"]
AuditMode = Literal["standard", "deep", "full"]
AuditVerdict = Literal["do_first", "second_tier", "practice", "pending", "do_not_touch"]
AuditRoute = Literal["evergreen_route", "new_term_route"]

AUDIT_LAYER_WEIGHTS: dict[AuditLayer, float] = {
    "demand": 0.25,
    "competition": 0.30,
    "fulfillment": 0.25,
    "monetization": 0.10,
    "time_risk": 0.10,
}

STANDARD_DIM_IDS: tuple[int, ...] = (1, 2, 3, 5, 8, 9, 10, 12, 14, 17, 19, 23)
DEEP_EXTRA_DIM_IDS: tuple[int, ...] = (13, 16, 21, 22, 24)
DEEP_DIM_IDS: tuple[int, ...] = tuple(sorted(STANDARD_DIM_IDS + DEEP_EXTRA_DIM_IDS))
ALL_DIM_IDS: tuple[int, ...] = tuple(range(1, 27))

_DEFAULT_SCORECARD_CSV = Path(__file__).resolve().parent.parent.parent / "config/audit_scorecard_26d.csv"

_LAYER_BY_DIM: dict[int, AuditLayer] = {
    1: "demand", 2: "demand", 3: "demand", 4: "demand", 5: "demand", 6: "demand", 7: "demand",
    8: "competition", 9: "competition", 10: "competition", 11: "competition", 12: "competition",
    13: "competition", 14: "competition", 15: "competition", 16: "competition",
    17: "fulfillment", 18: "fulfillment", 19: "fulfillment", 20: "fulfillment", 21: "fulfillment", 22: "fulfillment",
    23: "monetization", 24: "monetization",
    25: "time_risk", 26: "time_risk",
}

_DEFAULT_DIM_META: dict[int, tuple[str, str]] = {
    1: ("美国月均搜索量", "搜索量核实"),
    2: ("最新一月搜索量", "搜索量核实"),
    3: ("12 个月趋势（末3月/前3月）", "搜索量核实"),
    4: ("是否新词 + 数据截止月", "搜索量核实 / 谷歌趋势"),
    5: ("搜索意图", "搜索意图"),
    6: ("变体聚合", "搜索量核实 / 搜索意图"),
    7: ("长尾树与地区口径", "需求翻译 / SERP 解密"),
    8: ("难度分与等级 + 进前十外链预算", "关键词难度"),
    9: ("首页逐位建档", "SERP 解密"),
    10: ("占位标签", "SERP 解密"),
    11: ("专门经营验证", "SERP 解密 / 站点出词"),
    12: ("最弱占位者（硬性字段）", "SERP 解密"),
    13: ("行为可超越性（硬性字段）", "SERP 解密"),
    14: ("盘面天花板（硬性字段）", "SERP 解密"),
    15: ("首页结果条数", "SERP 解密"),
    16: ("广告竞争 vs 自然竞争", "搜索量核实"),
    17: ("页面形态匹配", "站内页面清单 / 站点出词"),
    18: ("产品难度与成本", "对手产品实测"),
    19: ("域名可用性与商标风险", "域名注册状态"),
    20: ("差异化点", "SERP 解密 / 页面军师"),
    21: ("内容缺口规划", "SERP 解密 / 谷歌搜索"),
    22: ("技术底线", "页面体检"),
    23: ("顶部出价区间", "搜索量核实"),
    24: ("对手实际收钱方式", "抓取网页 / 浏览器打开网页"),
    25: ("老词路线还是新词路线", "谷歌趋势 / 新词服务"),
    26: ("存量风险", "SERP 解密 / 搜索流量历史"),
}


@dataclass
class CompetitorSlot:
    """Single ranked SERP competitor record (Dimensions #9, #10, #11, #12, #13)."""

    position: int
    domain: str
    url: str = ""
    page_type: Literal["homepage", "inner"] = "inner"
    dr: float | None = None
    monthly_traffic: int | None = None
    domain_age_days: int | None = None
    slot_tag: Literal["dedicated", "authority", "emd", "platform", "unknown"] = "unknown"
    in_top_keywords: bool | None = None
    keyword_traffic: int | None = None
    ux_percentile: float | None = None  # 0-100 (lower = weaker user behavior, easier to beat)
    avg_duration_sec: float | None = None
    pages_per_visit: float | None = None
    bounce_rate: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditInput:
    """Unified input payload for the 26-dimension + 4-veto audit engine."""

    keyword: str
    site_type: SiteType = "tool"
    mode: AuditMode = "standard"

    # Layer 1: Demand
    avg_monthly_searches: int | None = None
    latest_month_searches: int | None = None
    estimated_search_volume_kd_tool: int | None = None  # Kept strictly separate from Planner volume
    monthly_search_volumes: list[dict[str, Any]] = field(default_factory=list)
    recent3_vs_prev3_pct: float | None = None
    is_new_term: bool = False
    in_planner_lag_window: bool = False
    data_cutoff_month: str = ""
    trends_stage: str = "unknown"  # rising / peaking / declining / flat / unknown
    search_intent: Literal["transactional", "commercial", "informational", "navigational", "unknown"] = "unknown"
    intent_confidence: float | None = None
    close_variants: list[str] = field(default_factory=list)
    related_queries: list[str] = field(default_factory=list)
    multilingual_notes: str = ""

    # Layer 2: Competition
    kd_score: float | None = None
    competitors: list[CompetitorSlot] = field(default_factory=list)
    top_results_count: int | None = None
    ads_competition_index: int | None = None  # 0-100
    serp_snapshot: SerpSnapshot | None = None

    # Layer 3: Fulfillment
    recommended_page_form: str = ""
    product_difficulty: Literal["thin_wrapper_ok", "medium_utility", "deep_product_required", "auto"] = "auto"
    use_trademark_as_brand: bool = False
    trademark_term: str = ""
    available_domains: list[str] = field(default_factory=list)
    has_matching_old_site: bool = False
    differentiation_target: str = ""
    content_gaps: list[str] = field(default_factory=list)
    tech_baseline: dict[str, Any] | None = None  # {"is_csr_shell": bool, "canonical_ok": bool, "robots_ok": bool}

    # Layer 4: Monetization
    low_top_of_page_bid_usd: float | None = None
    high_top_of_page_bid_usd: float | None = None
    competitor_pricing: str | None = None  # None -> strictly "待调研"

    # Layer 5: Time & Risk
    route_override: AuditRoute | None = None
    snapshot_date: str = ""  # YYYY-MM-DD
    recent_new_sites_count: int | None = None
    wrapper_clones_count: int | None = None  # Top-10 homogeneous wrapper clones (e.g. seedance = 6)
    seasonal_note: str = ""
    secondary_keywords: list[str] = field(default_factory=list)

    # Optional manual dimension overrides (0.0-5.0)
    score_overrides: dict[int, float] = field(default_factory=dict)


@dataclass
class DimensionScore:
    id: int
    layer: AuditLayer
    name: str
    score: float | None
    status: Literal["scored", "unverified", "skipped"]
    required_in_mode: bool
    summary: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class VetoHit:
    code: Literal["V1", "V2", "V3", "V4"]
    name: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditReport:
    keyword: str
    site_type: SiteType
    mode: AuditMode
    route: AuditRoute
    vetoes: list[VetoHit]
    weighted_score: float | None  # None when vetoed (never masked by weighted score)
    verdict: AuditVerdict
    layer_scores: dict[str, float | None]
    dimensions: list[DimensionScore]
    mandatory_fields: dict[str, Any]  # #12 weakest, #13 behavior, #14 contestable_slots
    pricing_status: str
    rd_budget_natural: str
    rd_budget_directory: str
    execution_checklist: dict[str, Any]
    risk_and_unverified: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "keyword": self.keyword,
            "site_type": self.site_type,
            "mode": self.mode,
            "route": self.route,
            "vetoes": [v.to_dict() for v in self.vetoes],
            "weighted_score": self.weighted_score,
            "verdict": self.verdict,
            "layer_scores": dict(self.layer_scores),
            "dimensions": [d.to_dict() for d in self.dimensions],
            "mandatory_fields": self.mandatory_fields,
            "pricing_status": self.pricing_status,
            "rd_budget_natural": self.rd_budget_natural,
            "rd_budget_directory": self.rd_budget_directory,
            "execution_checklist": self.execution_checklist,
            "risk_and_unverified": self.risk_and_unverified,
        }


def load_audit_scorecard(csv_path: str | Path | None = None) -> dict[str, Any]:
    """Load the 26-dimension + 4-veto CSV configuration."""
    path = Path(csv_path) if csv_path is not None else _DEFAULT_SCORECARD_CSV
    dimensions: dict[int, dict[str, str]] = {}
    vetoes: dict[str, dict[str, str]] = {}
    if not path.exists():
        for dim_id, (name, source) in _DEFAULT_DIM_META.items():
            dimensions[dim_id] = {
                "layer": _LAYER_BY_DIM[dim_id],
                "name": name,
                "criteria": "",
                "source": source,
            }
        return {"dimensions": dimensions, "vetoes": vetoes, "path": str(path)}

    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            code = str(row.get("编号") or "").strip()
            if not code:
                continue
            if code.upper().startswith("V"):
                vetoes[code.upper()] = {
                    "name": str(row.get("维度") or "").strip(),
                    "criteria": str(row.get("看什么与合格线") or "").strip(),
                    "source": str(row.get("数据来源") or "").strip(),
                }
            elif code.isdigit():
                dim_id = int(code)
                dimensions[dim_id] = {
                    "layer": _LAYER_BY_DIM.get(dim_id, "demand"),
                    "name": str(row.get("维度") or _DEFAULT_DIM_META.get(dim_id, ("", ""))[0]).strip(),
                    "criteria": str(row.get("看什么与合格线") or "").strip(),
                    "source": str(row.get("数据来源") or _DEFAULT_DIM_META.get(dim_id, ("", ""))[1]).strip(),
                }
    return {"dimensions": dimensions, "vetoes": vetoes, "path": str(path)}


def _clamp5(val: float) -> float:
    return round(max(0.0, min(5.0, float(val))), 2)


def _root_domain(domain: str) -> str:
    host = re.sub(r"^https?://", "", domain.lower().strip()).split("/", 1)[0].split(":", 1)[0]
    parts = [p for p in host.split(".") if p]
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def _infer_search_intent(keyword: str, site_type: SiteType) -> tuple[str, float]:
    kw = keyword.lower()
    if any(w in kw for w in ("maker", "generator", "converter", "remover", "calculator", "editor", "translator", "detector", "compressor", "checker", "download", "online", "free")):
        return "transactional", 0.85
    if any(w in kw for w in ("best ", "pricing", "software", "platform", "service", "agency", "alternative", "tool")):
        return "commercial", 0.78
    if any(w in kw for w in ("wiki", "guide", "how to", "what is", "tutorial", "formula", "chart")):
        return "informational", 0.82
    if site_type == "tool":
        return "transactional", 0.70
    if site_type == "guide":
        return "informational", 0.75
    return "commercial", 0.60


def _infer_slot_tag(slot: CompetitorSlot, keyword: str) -> Literal["dedicated", "authority", "emd", "platform", "unknown"]:
    if slot.slot_tag != "unknown":
        return slot.slot_tag
    rd = _root_domain(slot.domain)
    if rd in LOCKED_SLOT_DOMAINS or slot.domain.lower() in LOCKED_SLOT_DOMAINS or rd.endswith((".gov", ".mil")):
        return "platform"
    kw_slug = re.sub(r"[^a-z0-9]+", "", keyword.lower())
    dom_stem = re.sub(r"[^a-z0-9]+", "", rd.split(".", 1)[0])
    if kw_slug and dom_stem and (kw_slug in dom_stem or (len(dom_stem) >= 6 and dom_stem in kw_slug)):
        return "emd"
    if rd in MEGA_DOMAINS or (slot.dr is not None and slot.dr >= 65 and slot.page_type == "inner"):
        return "authority"
    if slot.page_type == "homepage":
        return "dedicated"
    return "unknown"


def _estimate_rd_budgets(kd: float | None, weakest_dr: float | None) -> tuple[str, str]:
    if kd is None:
        if weakest_dr is not None and weakest_dr <= 5:
            return (
                "15~35 自然外链 (RD)（仅按最弱位DR粗估，未含主词KD校准）",
                "110~260 目录/收录型外链（待补主词KD后复核）",
            )
        if weakest_dr is not None and weakest_dr <= 20:
            return (
                "20~45 自然外链 (RD)（仅按最弱位DR粗估，未含主词KD校准）",
                "120~300 目录/收录型外链（待补主词KD后复核）",
            )
        return "待补 KD/DR 后核算", "待补"
    if weakest_dr is not None and weakest_dr <= 5 and kd < 40:
        return "15~35 自然外链 (RD)", "110~260 目录/收录型外链 (按 DR 0 放大量)"
    if kd < 20:
        return "10~25 自然外链 (RD)", "80~180 目录/收录型外链"
    if kd < 40:
        return "20~50 自然外链 (RD)", "120~300 目录/收录型外链"
    if kd < 60:
        return "50~120 自然外链 (RD)", "300~600+ 目录型（仅靠目录难顶进前十）"
    return "150+ 高权重外链 (RD)", "纯目录外链无效（高门槛红海）"


def probe_competitor_pricing(domain: str, timeout: int = 8) -> str:
    """Lightweight, non-intrusive probe of competitor pricing pages (Dim #24).

    Never guesses pricing from CPC; returns '待调研' if unreadable or unclear.
    """
    base = domain if domain.startswith(("http://", "https://")) else f"https://{domain}"
    headers = {"User-Agent": "KeywordRadar/1.0"}
    found_modes: list[str] = []
    for path in ("/pricing", "/plans", "/"):
        url = urljoin(base, path)
        try:
            req = request.Request(url, headers=headers, method="GET")
            with request.urlopen(req, timeout=timeout) as resp:
                if getattr(resp, "status", 200) >= 400:
                    continue
                html = resp.read(120_000).decode("utf-8", "ignore").lower()
        except Exception:
            continue
        if any(tok in html for tok in ("/month", "per month", "monthly", "subscribe", "subscription", "/yr")):
            if "订阅制" not in found_modes:
                found_modes.append("订阅制")
        if any(tok in html for tok in ("credits", "credit pack", "pay as you go", "one-time")):
            if "积分/一次性付费" not in found_modes:
                found_modes.append("积分/一次性付费")
        if any(tok in html for tok in ("free tier", "free plan", "free credits", "start for free")):
            if "免费额度" not in found_modes:
                found_modes.append("免费额度")
        if "googlesyndication" in html or "adsbygoogle" in html:
            if "AdSense展示广告" not in found_modes:
                found_modes.append("AdSense展示广告")
        if found_modes:
            return f"已实抓 {domain}{path}: " + " + ".join(found_modes)
    return "待调研"


def probe_tech_baseline(url: str, timeout: int = 8) -> dict[str, Any]:
    """Check basic HTML SSR/CSR shell, canonical, and robots directives (Dim #22)."""
    target = url if url.startswith(("http://", "https://")) else f"https://{url}"
    try:
        req = request.Request(target, headers={"User-Agent": "KeywordRadar/1.0"}, method="GET")
        with request.urlopen(req, timeout=timeout) as resp:
            html = resp.read(160_000).decode("utf-8", "ignore")
    except Exception as exc:
        return {"reachable": False, "error": str(exc)}

    text_only = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<[^>]+>", " ", html, flags=re.IGNORECASE)
    visible_len = len(re.sub(r"\s+", " ", text_only).strip())
    is_csr_shell = visible_len < 180 and any(tok in html.lower() for tok in ('id="root"', 'id="__next"', 'id="app"'))
    canonical_ok = bool(re.search(r'<link[^>]+rel=["\']canonical["\']', html, re.IGNORECASE))
    noindex = bool(re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', html, re.IGNORECASE))
    return {
        "reachable": True,
        "visible_text_len": visible_len,
        "is_csr_shell": is_csr_shell,
        "canonical_ok": canonical_ok,
        "robots_ok": not noindex,
    }


def _hydrate_competitors(inp: AuditInput) -> list[CompetitorSlot]:
    if inp.competitors:
        out = []
        for slot in inp.competitors:
            tag = _infer_slot_tag(slot, inp.keyword)
            out.append(CompetitorSlot(**{**asdict(slot), "slot_tag": tag}))
        return sorted(out, key=lambda s: s.position)[:10]
    if inp.serp_snapshot and inp.serp_snapshot.items:
        out = []
        for item in inp.serp_snapshot.items[:10]:
            slot = CompetitorSlot(
                position=item.position,
                domain=item.domain,
                url=item.url,
                page_type="homepage" if item.is_homepage else "inner",
                domain_age_days=item.domain_age_days,
                slot_tag="dedicated" if item.is_dedicated_page else "unknown",
            )
            slot.slot_tag = _infer_slot_tag(slot, inp.keyword)
            out.append(slot)
        return out
    return []


def _analyze_board(competitors: list[CompetitorSlot], top_results_count: int | None) -> dict[str, Any]:
    total_shown = top_results_count if top_results_count is not None else len(competitors)
    domain_counts: dict[str, int] = {}
    locked_positions: list[int] = []
    contestable_positions: list[int] = []
    giant_slots = 0
    young_domains = 0
    dedicated_top3 = 0

    for slot in competitors[:10]:
        rd = _root_domain(slot.domain)
        if rd:
            domain_counts[rd] = domain_counts.get(rd, 0) + 1
        is_locked = slot.slot_tag == "platform" or rd in LOCKED_SLOT_DOMAINS or rd.endswith((".gov", ".mil"))
        if is_locked:
            locked_positions.append(slot.position)
        else:
            contestable_positions.append(slot.position)
        if rd in MEGA_DOMAINS or (slot.dr is not None and slot.dr >= 70):
            giant_slots += 1
        if slot.domain_age_days is not None and slot.domain_age_days <= 365:
            young_domains += 1
        if slot.position <= 3 and slot.slot_tag in ("dedicated", "emd"):
            dedicated_top3 += 1

    max_single_domain = max(domain_counts.items(), key=lambda kv: kv[1]) if domain_counts else ("", 0)

    # Identify weakest competitor (#12):
    # 1) Never pick locked platform/gov/mil slots (e.g. reddit.com, youtube.com, .gov) as weakest displaceable target.
    # 2) Guard against the vocal-remover bug: never treat #1 alone (DR > 40) from an incomplete (<4 slots) list as weakest.
    contestable_set = set(contestable_positions)
    contestable_pool = [s for s in competitors if s.position in contestable_set]
    dr_candidates = [s for s in contestable_pool if s.dr is not None]
    weakest: CompetitorSlot | None = None
    weakest_invalid_reason = ""
    if dr_candidates:
        cand = min(
            dr_candidates,
            key=lambda s: (
                s.dr if s.dr is not None else 999.0,
                s.ux_percentile if s.ux_percentile is not None else 999.0,
                s.domain_age_days if s.domain_age_days is not None else 999999,
                s.position,
            ),
        )
        # Enforce validation: if #1 has DR > 40 and no position > 1 has lower DR on a tiny (<4) sample, reject as incomplete!
        if cand.position == 1 and (cand.dr or 0) > 40.0 and len(competitors) < 4:
            weakest = None
            weakest_invalid_reason = (
                f"仅录入了 {len(competitors)} 条且 #1 {cand.domain}(DR {cand.dr:.0f}) 不可替代全十位最弱占位者，请补齐前十"
            )
        else:
            weakest = cand
    else:
        aged = [s for s in contestable_pool if s.domain_age_days is not None]
        weakest = min(aged, key=lambda s: (s.domain_age_days or 999999, s.position)) if aged else None

    aged_count = sum(1 for c in competitors if c.domain_age_days is not None)
    rdap_incomplete = bool(competitors and not dr_candidates and aged_count < max(1, len(competitors) // 2))
    is_fake_weak = bool(
        weakest is not None
        and weakest.domain_age_days is not None
        and weakest.domain_age_days >= 3650
    )
    dedicated_top5 = sum(1 for s in competitors[:5] if s.slot_tag in ("dedicated", "emd"))
    emd_or_dedicated_count = sum(1 for s in competitors[:10] if s.slot_tag in ("dedicated", "emd"))

    return {
        "total_shown": total_shown,
        "domain_counts": domain_counts,
        "max_single_domain": max_single_domain[0],
        "max_single_domain_count": max_single_domain[1],
        "giant_slots": giant_slots,
        "locked_positions": locked_positions,
        "contestable_positions": contestable_positions,
        "contestable_count": len(contestable_positions) if competitors else None,
        "young_domains": young_domains,
        "aged_count": aged_count,
        "rdap_incomplete": rdap_incomplete,
        "dedicated_top3": dedicated_top3,
        "dedicated_top5": dedicated_top5,
        "emd_or_dedicated_count": emd_or_dedicated_count,
        "weakest": weakest,
        "weakest_invalid_reason": weakest_invalid_reason,
        "is_fake_weak": is_fake_weak,
    }


def _check_vetoes(
    inp: AuditInput,
    board: dict[str, Any],
    avg_vol: int | None,
    latest_vol: int | None,
    trademark_hits: list[str],
    route: AuditRoute,
) -> list[VetoHit]:
    vetoes: list[VetoHit] = []

    # V1: Top-10 weakest competitor DR > 40 (only when weakest is validated and position > 1 or full >=5 board)
    weakest: CompetitorSlot | None = board["weakest"]
    if (
        weakest is not None
        and weakest.dr is not None
        and weakest.dr > 40.0
        and (weakest.position > 1 or len(inp.competitors) >= 5)
    ):
        vetoes.append(
            VetoHit(
                code="V1",
                name="最弱占位者也 > DR 40",
                reason=f"前十最弱占位者 #{weakest.position} {weakest.domain} DR 仍达 {weakest.dr:.0f} (>40)，新站无切入口",
            )
        )

    # V2: High KD (>= 70) + top positions held by long-term dedicated pages (or extreme KD >= 85)
    if inp.kd_score is not None:
        long_term_dedicated_top = sum(
            1
            for s in inp.competitors[:5]
            if s.slot_tag in ("dedicated", "emd")
            and (s.domain_age_days is None or s.domain_age_days >= 365)
        )
        if inp.kd_score >= 85.0 or (inp.kd_score >= 70.0 and (long_term_dedicated_top >= 2 or board["dedicated_top3"] >= 2)):
            vetoes.append(
                VetoHit(
                    code="V2",
                    name="难度高位 + 前几名长期专营页",
                    reason=f"KD={inp.kd_score:.1f} 且前排存在长期专营重兵，直接砍",
                )
            )

    # V3: Monthly volume < 100 AND not in new-term / planner-lag window
    confirmed_vol = latest_vol if latest_vol is not None else avg_vol
    both_below_100 = (
        confirmed_vol is not None
        and confirmed_vol < 100
        and (avg_vol is None or avg_vol < 100)
        and (latest_vol is None or latest_vol < 100)
    )
    if both_below_100 and route != "new_term_route" and not inp.is_new_term and not inp.in_planner_lag_window:
        vetoes.append(
            VetoHit(
                code="V3",
                name="月搜 < 100 且不在新词窗口",
                reason=f"确认月搜仅 {confirmed_vol} (<100) 且非新词真空期，量太小撑不起站",
            )
        )

    # V4: Core keyword is third-party trademark AND intends to use it directly as brand name
    if (trademark_hits or inp.trademark_term) and inp.use_trademark_as_brand:
        tm_label = inp.trademark_term or ", ".join(trademark_hits)
        vetoes.append(
            VetoHit(
                code="V4",
                name="主词是他人商标且要当品牌名",
                reason=f"命中商标「{tm_label}」且拟用作主品牌名，建议换非商标品牌名、词放路径和标题",
            )
        )

    return vetoes


def audit_keyword(
    inp: AuditInput,
    *,
    scorecard_path: str | Path | None = None,
    seeds: dict[str, Any] | None = None,
    probe_pricing: bool = False,
) -> AuditReport:
    """Run the 5-layer, 26-dimension + 4-veto audit for a single keyword."""
    card = load_audit_scorecard(scorecard_path)
    dim_meta = card["dimensions"]

    if inp.mode == "standard":
        active_ids = set(STANDARD_DIM_IDS)
    elif inp.mode == "deep":
        active_ids = set(DEEP_DIM_IDS)
    else:
        active_ids = set(ALL_DIM_IDS)

    # Hydrate monthly trend statistics if monthly_search_volumes given
    vol_stats = (
        analyze_monthly_volumes(inp.monthly_search_volumes, avg_monthly_searches=inp.avg_monthly_searches)
        if inp.monthly_search_volumes
        else None
    )
    avg_vol = inp.avg_monthly_searches
    latest_vol = inp.latest_month_searches
    if latest_vol is None and vol_stats is not None:
        latest_vol = vol_stats["latest_month_volume"]
    r3_pct = inp.recent3_vs_prev3_pct
    if r3_pct is None and vol_stats is not None:
        r3_pct = vol_stats["recent3_vs_prev3_pct"]
    cutoff_month = inp.data_cutoff_month or (vol_stats["latest_month_label"] if vol_stats else "")

    competitors = _hydrate_competitors(inp)
    board = _analyze_board(competitors, inp.top_results_count)
    weakest: CompetitorSlot | None = board["weakest"]

    trademark_hits = _detect_trademark_risk(inp.keyword, seeds=seeds)
    if inp.trademark_term and inp.trademark_term.lower() not in [t.lower() for t in trademark_hits]:
        trademark_hits.append(inp.trademark_term)

    # Auto-detect explosive breakout new term from Google Ads 12m series (e.g. perceptle: 0..0, 110, 2400, 74000)
    ads_breakout_new = False
    if vol_stats is not None and vol_stats["series"]:
        ser = vol_stats["series"]
        zeros_prefix = 0
        for v in ser:
            if v == 0:
                zeros_prefix += 1
            else:
                break
        if zeros_prefix >= 6 and (latest_vol or 0) >= 500:
            ads_breakout_new = True
        elif avg_vol and latest_vol and latest_vol >= max(5000, avg_vol * 4):
            ads_breakout_new = True

    # Determine route (Layer 5 Dim #25): New-term route vs Evergreen route
    route: AuditRoute
    if inp.route_override is not None:
        route = inp.route_override
    elif inp.is_new_term or inp.in_planner_lag_window or ads_breakout_new or inp.trends_stage == "rising":
        route = "new_term_route"
    else:
        route = "evergreen_route"

    # Optional live pricing probe (Dim #24) ONLY if requested & missing
    pricing_text = inp.competitor_pricing
    if not pricing_text and probe_pricing and competitors:
        for slot in competitors[:3]:
            if slot.slot_tag != "platform":
                res = probe_competitor_pricing(slot.domain)
                if res != "待调研":
                    pricing_text = res
                    break
    pricing_status = pricing_text if pricing_text else "待调研"

    # STEP 1: Evaluate 4 Hard Vetoes FIRST
    vetoes = _check_vetoes(inp, board, avg_vol, latest_vol, trademark_hits, route)

    # STEP 2: Score all 26 dimensions (active ones scored or marked unverified; inactive marked skipped)
    dim_scores: list[DimensionScore] = []

    def add_dim(dim_id: int, score: float | None, summary: str) -> None:
        meta = dim_meta.get(dim_id) or {
            "layer": _LAYER_BY_DIM[dim_id],
            "name": _DEFAULT_DIM_META[dim_id][0],
            "source": _DEFAULT_DIM_META[dim_id][1],
        }
        required = dim_id in active_ids
        if dim_id in inp.score_overrides:
            score = _clamp5(inp.score_overrides[dim_id])
        elif score is not None:
            # Strict 3-tier discrete scoring (0 / 3 / 5) to preserve real separation around 3.2 / 2.5
            score = 5.0 if score >= 4.0 else (3.0 if score >= 2.2 else 0.0)
        if not required and dim_id not in inp.score_overrides and score is None:
            status: Literal["scored", "unverified", "skipped"] = "skipped"
        elif score is None:
            status = "unverified"
        else:
            score = _clamp5(score)
            status = "scored"
        dim_scores.append(
            DimensionScore(
                id=dim_id,
                layer=_LAYER_BY_DIM[dim_id],
                name=meta["name"],
                score=score,
                status=status,
                required_in_mode=required,
                summary=summary,
                source=meta["source"],
            )
        )

    # --- Layer 1: Demand (25%) ---
    # #1 US avg monthly searches (always label source: 规划师 vs 难度估算)
    kd_vol_note = (
        f"（难度报告估 {inp.estimated_search_volume_kd_tool:,}，两口径不混用）"
        if inp.estimated_search_volume_kd_tool is not None
        else ""
    )
    if avg_vol is None:
        s1 = 3.0 if (inp.is_new_term or inp.in_planner_lag_window) else None
        add_dim(1, s1, f"规划师未收录（新词真空期）{kd_vol_note}" if s1 else f"待补：缺规划师月均{kd_vol_note}")
    else:
        if avg_vol >= 5_000:
            s1 = 5.0
        elif avg_vol >= 1_000 or (avg_vol >= 500 and latest_vol is not None and latest_vol >= 1_000):
            s1 = 3.0
        else:
            s1 = 0.0
        add_dim(1, s1, f"规划师月均 {avg_vol:,}{kd_vol_note}")

    # #2 Latest month searches (kept strictly separate from avg!)
    if latest_vol is None:
        add_dim(2, None, "待补：缺规划师最新一月")
    else:
        if latest_vol >= 5_000 or (latest_vol >= 1_500 and avg_vol is not None and latest_vol > avg_vol * 1.3):
            s2 = 5.0
        elif latest_vol >= 1_000:
            s2 = 3.0
        else:
            s2 = 0.0
        momentum = ""
        if avg_vol and latest_vol > avg_vol * 1.25:
            momentum = "（在涨）"
        elif avg_vol and latest_vol < avg_vol * 0.5:
            momentum = "（明显回落）"
        add_dim(2, s2, f"规划师最新 {latest_vol:,}{momentum}")

    # #3 12m trend (last 3m vs prev 3m + post-peak drop guard)
    drop_from_peak = vol_stats["drop_from_peak_pct"] if vol_stats is not None else None
    if r3_pct is not None:
        if drop_from_peak is not None and drop_from_peak <= -45.0:
            s3 = 0.0
            add_dim(3, s3, f"退潮下滑：末3月/前3月 {r3_pct:+.1f}%（自峰值 {vol_stats['peak_month_volume']:,} 回落 {drop_from_peak:.0f}%）")
        elif r3_pct >= 30.0:
            add_dim(3, 5.0, f"末3月/前3月 {r3_pct:+.1f}%（强劲上升）")
        elif r3_pct >= -15.0:
            add_dim(3, 3.0, f"末3月/前3月 {r3_pct:+.1f}%（平稳）")
        else:
            add_dim(3, 0.0, f"末3月/前3月 {r3_pct:+.1f}%（下滑）")
    elif avg_vol and latest_vol is not None:
        delta = ((latest_vol - avg_vol) / max(1, avg_vol)) * 100.0
        s3 = 5.0 if delta >= 30 else (3.0 if delta >= -15 else 0.0)
        add_dim(3, s3, f"最新月相对月均 {delta:+.1f}%（无完整12月序列）")
    else:
        add_dim(3, None, "待补：缺少 12 个月趋势数据")

    # #4 New term + data cutoff month
    if inp.is_new_term or inp.in_planner_lag_window:
        add_dim(4, 4.2, f"新词/真空期词（截止月 {cutoff_month or '近期'}，规划师滞后正常）")
    elif cutoff_month:
        add_dim(4, 3.2, f"存量老词（数据截止 {cutoff_month}）")
    else:
        add_dim(4, 3.0 if 4 in active_ids else None, "数据截止月未注明")

    # #5 Search intent
    intent_val = inp.search_intent
    intent_conf = inp.intent_confidence
    if intent_val == "unknown":
        intent_val, intent_conf = _infer_search_intent(inp.keyword, inp.site_type)  # type: ignore[assignment]
    if intent_val == "transactional":
        s5 = 5.0
    elif intent_val == "commercial":
        s5 = 4.0
    elif intent_val == "informational":
        s5 = 3.5 if inp.site_type == "guide" else 2.4
    else:
        s5 = 1.5
    conf_txt = f"（置信度 {intent_conf:.0%}）" if intent_conf is not None else ""
    add_dim(5, s5, f"意图={intent_val}{conf_txt}")

    # #6 Variant aggregation
    if inp.close_variants:
        add_dim(6, 4.0, f"已聚合 {len(inp.close_variants)} 个同义变体至单页: {', '.join(inp.close_variants[:3])}")
    else:
        add_dim(6, 3.0 if 6 in active_ids else None, "无额外变体记录")

    # #7 Long-tail tree & regions
    if inp.related_queries or inp.multilingual_notes:
        s7 = 4.2 if len(inp.related_queries) >= 4 else 3.5
        add_dim(7, s7, f"相关词 {len(inp.related_queries)} 个" + (f"；{inp.multilingual_notes}" if inp.multilingual_notes else ""))
    else:
        add_dim(7, None, "待补：相关搜索/多语种未查")

    # --- Layer 2: Competition (30%) ---
    # #8 KD + backlink budget
    rd_nat, rd_dir = _estimate_rd_budgets(inp.kd_score, weakest.dr if weakest else None)
    if inp.kd_score is None:
        add_dim(8, None, f"待补 KD（估算外链: {rd_nat} / {rd_dir}）")
    else:
        if inp.kd_score < 20:
            s8 = 5.0
        elif inp.kd_score < 35:
            s8 = 4.0
        elif inp.kd_score < 50:
            s8 = 3.0
        elif inp.kd_score < 65:
            s8 = 1.8
        else:
            s8 = 0.5
        add_dim(8, s8, f"KD={inp.kd_score:.1f}；预算: {rd_nat} | {rd_dir}")

    # #9 Top-10 per-slot dossier
    if competitors:
        has_dr = sum(1 for c in competitors if c.dr is not None)
        has_age = sum(1 for c in competitors if c.domain_age_days is not None)
        s9 = 4.5 if board["young_domains"] >= 3 else (3.8 if board["young_domains"] >= 1 else 2.5)
        add_dim(9, s9, f"已建档 {len(competitors)} 位（含DR {has_dr}位 / 域龄 {has_age}位，1年内新站 {board['young_domains']}个）")
    else:
        add_dim(9, None, "待补：未建档首页前十")

    # #10 Slot tags
    if competitors:
        tag_counts: dict[str, int] = {}
        for c in competitors:
            tag_counts[c.slot_tag] = tag_counts.get(c.slot_tag, 0) + 1
        emd_ded = tag_counts.get("dedicated", 0) + tag_counts.get("emd", 0)
        s10 = 2.0 if (emd_ded >= 6 and board["young_domains"] == 0) else (4.0 if tag_counts.get("authority", 0) >= 3 or board["young_domains"] >= 2 else 3.2)
        add_dim(10, s10, f"占位分布: {tag_counts}")
    else:
        add_dim(10, None, "待补：未标注占位标签")

    # #11 Dedicated operation verification
    verified_ded = [c for c in competitors if c.in_top_keywords is True]
    if verified_ded:
        sample = verified_ded[0]
        kw_tr = f"（该词月带 {sample.keyword_traffic:,} 流量）" if sample.keyword_traffic else ""
        add_dim(11, 3.8, f"已验证 {len(verified_ded)} 个真专营对手，如 {sample.domain}{kw_tr}")
    else:
        add_dim(11, None, "待补：未核对手主力流量词表")

    # #12 Weakest competitor (HARD REQUIRED FIELD)
    if weakest is not None and weakest.dr is not None:
        if board["is_fake_weak"]:
            s12 = 3.0
            age_yr = round((weakest.domain_age_days or 0) / 365.0, 1)
            weakest_summary = f"#{weakest.position} {weakest.domain}（DR {weakest.dr:.0f}，{age_yr}年老域假弱位）"
        else:
            if weakest.dr <= 15:
                s12 = 5.0
            elif weakest.dr <= 30:
                s12 = 3.0
            else:
                s12 = 0.0
            ux_txt = f"，行为第 {weakest.ux_percentile:.0f} 百分位" if weakest.ux_percentile is not None else ""
            weakest_summary = f"#{weakest.position} {weakest.domain}（DR {weakest.dr:.0f}{ux_txt}）"
        add_dim(12, s12, weakest_summary)
    elif weakest is not None and weakest.domain_age_days is not None:
        # RDAP age only indicates site age, NOT domain authority (DR). Never treat missing-DR board as fully verified.
        if board["rdap_incomplete"]:
            weakest_summary = f"#{weakest.position} {weakest.domain}（域龄 {weakest.domain_age_days}天；RDAP覆盖不足 {board['aged_count']}/{len(competitors)} 且缺DR，不可据此判强弱）"
            add_dim(12, None, weakest_summary)
        else:
            s12 = 5.0 if weakest.domain_age_days <= 180 else (3.0 if weakest.domain_age_days <= 365 else 0.0)
            weakest_summary = f"#{weakest.position} {weakest.domain}（域龄 {weakest.domain_age_days}天，DR待补；域龄仅代表新旧不代表权重）"
            add_dim(12, s12, weakest_summary)
    else:
        if board["rdap_incomplete"]:
            weakest_summary = f"待补（RDAP域龄覆盖不足 {board['aged_count']}/{len(competitors)} 且缺DR，不可判为0新站）"
        else:
            weakest_summary = board["weakest_invalid_reason"] or "待补（硬性字段：缺最弱占位者 DR/行为分位）"
        add_dim(12, None, weakest_summary)

    # #13 Behavior beatability (HARD REQUIRED FIELD)
    beh_slots = [c for c in competitors if c.ux_percentile is not None or c.avg_duration_sec is not None]
    if beh_slots:
        min_ux = min((c.ux_percentile for c in beh_slots if c.ux_percentile is not None), default=None)
        top_dur = max((c.avg_duration_sec for c in beh_slots[:3] if c.avg_duration_sec is not None), default=None)
        if min_ux is not None:
            s13 = 4.8 if min_ux <= 30 else (3.6 if min_ux <= 55 else 2.2)
            behavior_summary = f"最弱行为第 {min_ux:.0f} 百分位" + (f"；前排最长停留 {top_dur:.0f}s" if top_dur else "")
        else:
            s13 = 2.5 if (top_dur is not None and top_dur >= 50) else 3.8
            behavior_summary = f"前排代表停留 {top_dur:.0f}s（高停留需真实产品力）" if top_dur else "已采集部分行为数据"
        add_dim(13, s13, behavior_summary)
    else:
        behavior_summary = "待补（硬性字段：缺对手人均页数/停留/跳出）"
        add_dim(13, None, behavior_summary)

    # #14 Board ceiling / contestable slots (HARD REQUIRED FIELD)
    if board["contestable_count"] is not None:
        cc = int(board["contestable_count"])
        if cc >= 7:
            s14 = 4.8
        elif cc >= 5:
            s14 = 4.0
        elif cc == 4:
            s14 = 2.6
        else:
            s14 = 1.2
        dom_max = f"{board['max_single_domain']} 占 {board['max_single_domain_count']} 席" if board["max_single_domain_count"] >= 2 else "无单域霸屏"
        ceiling_summary = f"可争 {cc} 席（位置 {board['contestable_positions']}）；{dom_max}；大站 {board['giant_slots']} 席"
        add_dim(14, s14, ceiling_summary)
    else:
        ceiling_summary = "待补（硬性字段：缺前十盘面席位统计）"
        add_dim(14, None, ceiling_summary)

    # #15 Top-10 results count (low recall with high EMD/dedicated share != open board!)
    if board["total_shown"] > 0:
        shown = board["total_shown"]
        emd_share = board["emd_or_dedicated_count"] / max(1, len(competitors)) if competitors else 0.0
        if shown < 10 and emd_share >= 0.5:
            add_dim(15, 0.0, f"首页仅 {shown} 条但专营/直拼首页已占 {board['emd_or_dedicated_count']}/{len(competitors)}（新词召回不足且直拼已被抢，非空位多）")
        elif shown < 10:
            add_dim(15, 3.0, f"首页仅 {shown} 条结果（可能为新词召回不足，需结合直拼占比判断）")
        else:
            add_dim(15, 3.0, f"首页满 {shown} 条")
    else:
        add_dim(15, None, "待补：首页结果条数未知")

    # #16 Paid vs Organic competition separation
    if inp.ads_competition_index is not None:
        if avg_vol is not None and avg_vol < 500 and inp.ads_competition_index >= 80:
            s16 = 1.5
            msg16 = f"广告竞争 {inp.ads_competition_index}/100 但月搜仅 {avg_vol}（广告高≠自然好做）"
        elif inp.ads_competition_index <= 30:
            s16 = 4.2
            msg16 = f"广告竞争仅 {inp.ads_competition_index}/100（低投放蓝海）"
        else:
            s16 = 3.2
            msg16 = f"广告竞争 {inp.ads_competition_index}/100（与自然竞争分列）"
        add_dim(16, s16, msg16)
    else:
        add_dim(16, None, "待补：缺少规划师广告竞争度")

    # --- Layer 3: Fulfillment (25%) ---
    # #17 Page form matching
    page_form = inp.recommended_page_form
    if not page_form:
        if inp.has_matching_old_site and (avg_vol is not None and avg_vol < 1500):
            page_form = "老站内页试水"
        elif route == "new_term_route":
            page_form = "新站首页直拼主词（留吃下代版本）"
        elif inp.site_type == "tool":
            page_form = "工具主站首页 + 教程/尺寸长尾内页双拼"
        else:
            page_form = "结构化专题目录站"
    add_dim(17, 4.0, f"建议形态：{page_form}")

    # #18 Product difficulty & cost
    deliv_100, deliv_note = assess_delivery_cost(inp.keyword, inp.site_type)
    if inp.product_difficulty == "thin_wrapper_ok":
        s18 = 4.5
        msg18 = "轻套壳/直拼即可承接"
    elif inp.product_difficulty == "deep_product_required":
        s18 = 2.2
        msg18 = "高产品体验门槛（纯套壳做不出前排停留分）"
    elif inp.product_difficulty == "medium_utility":
        s18 = 3.6
        msg18 = "中等工具开发门槛（需完整可用交互）"
    else:
        s18 = round(deliv_100 / 20.0, 2)
        msg18 = f"自动交付评估 {deliv_100:.0f}/100：{deliv_note}"
    add_dim(18, s18, msg18)

    # #19 Domain availability & trademark risk
    if trademark_hits:
        s19 = 2.0 if not inp.use_trademark_as_brand else 0.0
        msg19 = f"含商标「{', '.join(trademark_hits)}」；已规避品牌名（词放路径/标题）" if not inp.use_trademark_as_brand else f"含商标「{', '.join(trademark_hits)}」且拟当品牌名（触发 V4）"
    elif inp.available_domains:
        s19 = 4.6
        msg19 = f"无商标冲突，可注册域: {', '.join(inp.available_domains[:3])}"
    else:
        s19 = 3.8
        msg19 = "未命中已知强商标（上线前请用 RDAP 实时核可注册域）"
    add_dim(19, s19, msg19)

    # #20 Differentiation point
    if inp.differentiation_target:
        add_dim(20, 4.0, f"对标超越目标：{inp.differentiation_target}")
    else:
        add_dim(20, None, "待补：未锁定具体超越对手与行为目标")

    # #21 Content gap planning
    if inp.content_gaps:
        add_dim(21, 4.2, f"规划内容缺口页：{', '.join(inp.content_gaps[:4])}")
    else:
        add_dim(21, None, "待补：未梳理尺寸表/教程/对比页缺口")

    # #22 Technical baseline
    if inp.tech_baseline:
        tb = inp.tech_baseline
        if tb.get("is_csr_shell") or tb.get("robots_ok") is False:
            add_dim(22, 1.0, f"技术底线不达标: {tb}")
        elif tb.get("canonical_ok", True):
            add_dim(22, 4.5, "SSR 首屏完整、canonical 与 robots 正常")
        else:
            add_dim(22, 3.0, "可抓取但缺 canonical 标签")
    else:
        add_dim(22, None, "待补：未跑技术体检（CSR/canonical/robots）")

    # --- Layer 4: Monetization (10%) ---
    # #23 Top-of-page bid range
    if inp.low_top_of_page_bid_usd is not None or inp.high_top_of_page_bid_usd is not None:
        lo = inp.low_top_of_page_bid_usd or 0.0
        hi = inp.high_top_of_page_bid_usd or lo
        if hi >= 5.0 or lo >= 2.0:
            s23 = 4.8
        elif hi >= 2.0 or lo >= 0.8:
            s23 = 3.8
        elif hi >= 0.8:
            s23 = 2.8
        else:
            s23 = 1.6
        add_dim(23, s23, f"顶部出价 ${lo:.2f} ~ ${hi:.2f}")
    else:
        add_dim(23, None, "待补：未查顶部出价区间")

    # #24 Competitor actual monetization (HARD RULE: never guess from CPC!)
    if pricing_status != "待调研":
        add_dim(24, 4.0, pricing_status)
    else:
        add_dim(24, None, "待调研（未读对手价格页，严禁凭出价推结论）")

    # --- Layer 5: Time & Risk (10%) ---
    # #25 Route (evergreen vs new term)
    if route == "new_term_route":
        s25 = 4.4 if inp.trends_stage != "declining" else 2.2
        add_dim(25, s25, f"新词路线（趋势={inp.trends_stage}，抢时间窗口）")
    else:
        s25 = 3.8
        add_dim(25, s25, "老词路线（看稳定月搜与盘面难度）")

    # #26 Existing risks (snapshot freshness, new sites rushing in, seasonality)
    risk_notes: list[str] = []
    s26 = 3.8
    if inp.snapshot_date:
        try:
            snap_dt = datetime.strptime(inp.snapshot_date[:10], "%Y-%m-%d").date()
            age_days = max(0, (date.today() - snap_dt).days)
            risk_notes.append(f"盘面快照 {inp.snapshot_date}（距今 {age_days} 天）")
            if age_days > 14:
                s26 -= 0.8
        except ValueError:
            risk_notes.append(f"盘面快照 {inp.snapshot_date}")
    if inp.recent_new_sites_count is not None:
        risk_notes.append(f"近期涌入新站 {inp.recent_new_sites_count} 个")
        if inp.recent_new_sites_count >= 6:
            s26 -= 1.5
        elif inp.recent_new_sites_count >= 4:
            s26 -= 0.6
    if inp.seasonal_note:
        risk_notes.append(inp.seasonal_note)
        s26 -= 0.6
    if trademark_hits:
        risk_notes.append(f"含商标风险({', '.join(trademark_hits)})")
        s26 -= 0.5
    add_dim(26, _clamp5(s26) if (risk_notes or 26 in active_ids) else None, "；".join(risk_notes) or "常规存量风险")

    # STEP 3: Aggregate 5-layer scores (0-5 scale)
    layer_scores: dict[str, float | None] = {}
    for layer in AUDIT_LAYER_WEIGHTS:
        vals = [d.score for d in dim_scores if d.layer == layer and d.score is not None]
        layer_scores[layer] = round(sum(vals) / len(vals), 2) if vals else None

    d_by_id = {d.id: d for d in dim_scores}
    missing_hard_board = (
        d_by_id[12].status == "unverified"
        or d_by_id[14].status == "unverified"
        or layer_scores["competition"] is None
    )
    missing_evergreen_volume = (
        avg_vol is None
        and latest_vol is None
        and inp.estimated_search_volume_kd_tool is None
    )

    if vetoes:
        weighted_score: float | None = None
        verdict: AuditVerdict = "do_not_touch"
    elif route == "new_term_route":
        # Separate standard for new terms: do NOT mix with evergreen 3.2 scale
        weighted_score = None
        if (inp.wrapper_clones_count is not None and inp.wrapper_clones_count >= 5) or (
            inp.recent_new_sites_count is not None and inp.recent_new_sites_count >= 6 and inp.trends_stage == "declining"
        ):
            verdict = "do_not_touch"
        elif missing_hard_board:
            verdict = "pending"
        elif weakest is not None and (weakest.dr is None or weakest.dr <= 15.0):
            verdict = "practice"
        else:
            verdict = "pending"
    elif missing_hard_board or missing_evergreen_volume:
        # Hard rule: missing mandatory competition fields or evergreen search volume -> pending, NO weighted score!
        weighted_score = None
        verdict = "pending"
    else:
        present_weight = sum(w for layer, w in AUDIT_LAYER_WEIGHTS.items() if layer_scores[layer] is not None)
        weighted_score = (
            round(
                sum((layer_scores[layer] or 0.0) * w for layer, w in AUDIT_LAYER_WEIGHTS.items() if layer_scores[layer] is not None)
                / present_weight,
                2,
            )
            if present_weight > 0
            else 0.0
        )

        # Tough second-tier check: entrenched top-5 dedicated pages (e.g. vocal remover) or fake-weak + 3x platform + unread pricing (real estate video)
        entrenched_hard_fight = (
            (board["dedicated_top5"] >= 4 and (inp.kd_score or 0) >= 45.0)
            or board["is_fake_weak"]
            or (board["max_single_domain_count"] >= 3 and pricing_status == "待调研")
        )
        if weighted_score < 2.5:
            verdict = "do_not_touch"
        elif weighted_score >= 3.2 and not entrenched_hard_fight:
            verdict = "do_first"
        else:
            verdict = "second_tier"

    # Build mandatory fields, execution checklist, and risk/unverified list
    mandatory_fields = {
        "dim12_weakest_competitor": weakest_summary,
        "dim13_behavior_beatable": behavior_summary,
        "dim14_contestable_slots": ceiling_summary,
    }
    unverified_dims = [f"#{d.id} {d.name}（{d.summary}）" for d in dim_scores if d.status == "unverified"]

    if weakest is not None:
        target_line = f"挤掉 #{weakest.position} {weakest.domain}（DR {weakest.dr if weakest.dr is not None else '待补'}）"
        if weakest.ux_percentile is not None:
            target_line += f"，超越其行为第 {weakest.ux_percentile:.0f} 百分位"
        if weakest.avg_duration_sec is not None:
            target_line += f"（原停留 {weakest.avg_duration_sec:.0f}s，目标停留 >120s / 人均 4 页）"
    else:
        target_line = "先补齐前十盘面，锁定具体可挤掉的最弱位次"

    execution_checklist = {
        "homepage_keyword": inp.keyword,
        "secondary_keywords": list(inp.secondary_keywords),
        "recommended_page_form": page_form,
        "target_slot": target_line,
        "brand_domain_rule": (
            f"换非商标品牌名，把「{inp.keyword}」放路径和标题" if trademark_hits else "可用精准/半精准品牌域名"
        ),
        "backlink_budget_natural": rd_nat,
        "backlink_budget_directory": rd_dir,
        "v1_done_criteria": (
            "首版上线并进入首页稳定 5~10 名，保留域名承接下一代版本号"
            if route == "new_term_route"
            else f"{target_line}；稳定在首页 5~10 名算完成第一版"
        ),
    }
    risk_and_unverified = {
        "vetoes": [f"{v.code} {v.name}: {v.reason}" for v in vetoes],
        "recent_new_sites_count": inp.recent_new_sites_count,
        "giant_slots": board["giant_slots"],
        "max_single_domain": (
            f"{board['max_single_domain']} ({board['max_single_domain_count']} 席)"
            if board["max_single_domain_count"] >= 2
            else "无"
        ),
        "snapshot_date": inp.snapshot_date or "未注明",
        "pricing_status": pricing_status,
        "unverified_dimensions": unverified_dims,
    }

    return AuditReport(
        keyword=inp.keyword,
        site_type=inp.site_type,
        mode=inp.mode,
        route=route,
        vetoes=vetoes,
        weighted_score=weighted_score,
        verdict=verdict,
        layer_scores=layer_scores,
        dimensions=dim_scores,
        mandatory_fields=mandatory_fields,
        pricing_status=pricing_status,
        rd_budget_natural=rd_nat,
        rd_budget_directory=rd_dir,
        execution_checklist=execution_checklist,
        risk_and_unverified=risk_and_unverified,
    )


def audit_batch(
    items: list[dict[str, Any]],
    *,
    default_mode: AuditMode = "standard",
    scorecard_path: str | Path | None = None,
    seeds: dict[str, Any] | None = None,
    probe_pricing: bool = False,
) -> list[AuditReport]:
    """Run audit_keyword across a batch of JSON-serializable candidate dicts."""
    reports: list[AuditReport] = []
    for raw in items:
        comp_objs = [
            CompetitorSlot(**c) if isinstance(c, dict) else c
            for c in (raw.get("competitors") or [])
        ]
        payload = {k: v for k, v in raw.items() if k != "competitors"}
        payload.setdefault("mode", default_mode)
        if "score_overrides" in payload and isinstance(payload["score_overrides"], dict):
            payload["score_overrides"] = {int(k): float(v) for k, v in payload["score_overrides"].items()}
        inp = AuditInput(competitors=comp_objs, **payload)
        reports.append(
            audit_keyword(inp, scorecard_path=scorecard_path, seeds=seeds, probe_pricing=probe_pricing)
        )

    order = {"do_first": 0, "second_tier": 1, "practice": 2, "pending": 3, "do_not_touch": 4}
    reports.sort(key=lambda r: (order.get(r.verdict, 9), -(r.weighted_score if r.weighted_score is not None else -1.0)))
    return reports


def render_audit_markdown(reports: list[AuditReport]) -> str:
    """Render the fixed 4-section audit deliverable (Ranking, Master Table, Execution Checklist, Risk & Unverified)."""
    lines: list[str] = ["# 关键词审核报告（5 层 26 维 · 0/3/5 三档 + 4 票否决）", ""]

    # Section 1: Priority ranking
    lines.append("## 一、优先级排序（先做 / 第二档 / 新词练手 / 待定 / 不做）")
    verdict_labels = {
        "do_first": "🔥 先做（老词加权 >= 3.2 且盘面可打）",
        "second_tier": "⚔️ 第二档（能打但难 / 待补变现）",
        "practice": "🧪 新词练手（新词独立标准，不算老词主候选）",
        "pending": "⏳ 待定（缺硬字段，不出加权分）",
        "do_not_touch": "⛔ 不做（命中否决 / 套壳已满 / < 2.5）",
    }
    for bucket in ("do_first", "second_tier", "practice", "pending", "do_not_touch"):
        group = [r for r in reports if r.verdict == bucket]
        if not group:
            continue
        lines.append(f"\n### {verdict_labels[bucket]}")
        for r in group:
            if r.vetoes:
                score_txt = f"**一票否决（{', '.join(v.code for v in r.vetoes)}）**"
                reason = r.vetoes[0].reason
            elif r.weighted_score is None:
                score_txt = "**新词独立判法**" if r.route == "new_term_route" else "**待定（缺硬字段不出分）**"
                reason = f"{r.mandatory_fields['dim12_weakest_competitor']}；{r.mandatory_fields['dim14_contestable_slots']}"
            else:
                score_txt = f"**{r.weighted_score:.2f} / 5.0**"
                reason = f"{r.mandatory_fields['dim12_weakest_competitor']}；{r.mandatory_fields['dim14_contestable_slots']}"
            lines.append(f"- **`{r.keyword}`**（{score_txt}｜{r.route}）：{reason}")

    # Section 2: Master table
    lines.extend([
        "",
        "## 二、审核主表",
        "",
        "| 关键词 | 路线 | 月均 / 最新月（标明口径） | 难度 (KD) | 最弱占位者 (#12) | 可争席位 (#14) | 顶部出价 (#23) | 对手收钱 (#24) | 得分 | 结论 |",
        "|---|---|---|---|---|---|---|---|---:|---|",
    ])
    zh_verdict = {
        "do_first": "先做",
        "second_tier": "第二档(能打但难)",
        "practice": "新词练手",
        "pending": "待定",
        "do_not_touch": "不做",
    }
    for r in reports:
        d_map = {d.id: d for d in r.dimensions}
        vol_txt = f"{d_map[1].summary} / {d_map[2].summary}"
        kd_txt = d_map[8].summary.split("；", 1)[0]
        bid_txt = d_map[23].summary
        if r.vetoes:
            score_txt = f"否决({','.join(v.code for v in r.vetoes)})"
        elif r.weighted_score is None:
            score_txt = "新词标准" if r.route == "new_term_route" else "待定"
        else:
            score_txt = f"{r.weighted_score:.2f}"
        lines.append(
            f"| `{r.keyword}` | {'新词' if r.route == 'new_term_route' else '老词'} | {vol_txt} | {kd_txt} | "
            f"{r.mandatory_fields['dim12_weakest_competitor']} | {r.mandatory_fields['dim14_contestable_slots']} | "
            f"{bid_txt} | {r.pricing_status} | {score_txt} | **{zh_verdict[r.verdict]}** |"
        )

    # Section 3: Execution checklist (for actionable items)
    lines.extend(["", "## 三、执行清单（仅针对先做 / 第二档 / 练手词）", ""])
    actionable = [r for r in reports if r.verdict in ("do_first", "second_tier", "practice")]
    if not actionable:
        lines.append("- 本批暂无直接进入执行阶段的词。")
    for r in actionable:
        ec = r.execution_checklist
        sec = f"；顺带第二词：{', '.join(ec['secondary_keywords'])}" if ec["secondary_keywords"] else ""
        lines.extend([
            f"### `{r.keyword}`（{zh_verdict[r.verdict]}）",
            f"- **首页主词**：`{ec['homepage_keyword']}`{sec}",
            f"- **目标挤掉位次**：{ec['target_slot']}",
            f"- **页面形态与域名策略**：{ec['recommended_page_form']}；{ec['brand_domain_rule']}",
            f"- **外链预算**：{ec['backlink_budget_natural']} / {ec['backlink_budget_directory']}",
            f"- **第一版完成标准**：{ec['v1_done_criteria']}",
            "",
        ])

    # Section 4: Risk & unverified checklist
    lines.extend(["## 四、风险与未查项清单", ""])
    for r in reports:
        ru = r.risk_and_unverified
        lines.append(f"- **`{r.keyword}`**：")
        lines.append(f"  - 硬性三项：#12 {r.mandatory_fields['dim12_weakest_competitor']} ｜ #13 {r.mandatory_fields['dim13_behavior_beatable']} ｜ #14 {r.mandatory_fields['dim14_contestable_slots']}")
        lines.append(f"  - 盘面与时效：大站占 {ru['giant_slots']} 席；单域最多 {ru['max_single_domain']}；快照日期 {ru['snapshot_date']}；对手变现 `{ru['pricing_status']}`")
        if ru["vetoes"]:
            lines.append(f"  - 触发否决：{'；'.join(ru['vetoes'])}")
        if ru["unverified_dimensions"]:
            lines.append(f"  - 未查/待补项：{'；'.join(ru['unverified_dimensions'][:6])}")

    if any("DR " in r.mandatory_fields.get("dim12_weakest_competitor", "") for r in reports):
        lines.extend(["", "---", "> *DR 数据来源：Domain Rating by Ahrefs（官方免费 API，仅作初筛信号，外链引用域与真实流量需另行核验）。*"])

    return "\n".join(lines).strip() + "\n"


def export_audit_csv(reports: list[AuditReport], out_path: str | Path | None = None) -> str:
    """Export master audit table to UTF-8 CSV (optionally writing to disk)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "keyword", "route", "mode", "verdict", "weighted_score", "vetoes",
        "demand_score", "competition_score", "fulfillment_score", "monetization_score", "time_risk_score",
        "weakest_competitor_#12", "behavior_beatable_#13", "contestable_slots_#14",
        "pricing_status_#24", "rd_budget_natural", "rd_budget_directory",
    ])
    for r in reports:
        writer.writerow([
            r.keyword,
            r.route,
            r.mode,
            r.verdict,
            "" if r.weighted_score is None else r.weighted_score,
            ";".join(v.code for v in r.vetoes),
            r.layer_scores.get("demand", ""),
            r.layer_scores.get("competition", ""),
            r.layer_scores.get("fulfillment", ""),
            r.layer_scores.get("monetization", ""),
            r.layer_scores.get("time_risk", ""),
            r.mandatory_fields["dim12_weakest_competitor"],
            r.mandatory_fields["dim13_behavior_beatable"],
            r.mandatory_fields["dim14_contestable_slots"],
            r.pricing_status,
            r.rd_budget_natural,
            r.rd_budget_directory,
        ])
    text = buf.getvalue()
    if out_path is not None:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8-sig")
    return text
