"""Unified 3-Stage Discovery -> Google Ads -> SerpAPI+DR Funnel Runner."""

from __future__ import annotations

from collections import Counter
import csv
from datetime import UTC, date, datetime, timedelta
import json
import math
from pathlib import Path
import re
from typing import Any

from .analyzers.classifier import classify_site_type
from .analyzers.scorer import _estimate_contestable_slots
from .channels import ChannelContext, ChannelRegistry, ChannelResult, ChannelSignal, build_default_registry
from .channels.base import detect_modality, derive_generic_term, has_brand_risk, has_manual_gap
from .collectors.ahrefs_dr_client import AhrefsDrClient
from .collectors.google_ads_client import GoogleAdsClient, analyze_monthly_volumes
from .collectors.rdap_client import registrable_domain
from .collectors.serp_client import SerpClient
from .config import RadarConfig, load_seeds
from .db import RadarDB
from .emd_checker import EmdChecker, clean_emd_slug
from .integrations.google_sheets_sync import GoogleSheetsSync, explain_discovery_keyword
from .models import LOCKED_SLOT_DOMAINS, MEGA_DOMAINS, RawSignal, SerpSnapshot

_NOISE_RE = re.compile(
    r"\b(nfl|nba|mlb|nhl|fifa|uefa|premier\s+league|champions\s+league|world\s+cup|"
    r"election|senate|congress|president|weather|forecast|stock\s+price|earnings|"
    r"killed|shooting|murder|arrested|earthquake|hurricane|death|obituary|"
    r"scores?|highlights|standings|playoffs|box\s+office|"
    r"nginx|pytorch|tensorflow|kubernetes|docker|nextjs|react\s+native|typescript|"
    r"python\s+sdk|mcp\s+server|cli-anything|bughunter|openvino|firecrawl|opensre|"
    r"last30days-skill|stitch-skills|subagents-mcp|minimind|plugins|superpowers|"
    r"app-store-compliance|ghost-downloader|autoclip|affine)\b",
    re.I,
)
_GENERIC_STOPWORDS = frozenset({
    "home", "tools", "templates", "trending", "ai", "video", "image", "app",
    "free", "online", "best", "new", "login", "signup", "pricing", "about",
})


def is_signal_noise(keyword: str, source: str) -> bool:
    kw = re.sub(r"\s+", " ", (keyword or "")).strip()
    words = kw.split()
    if len(kw) < 3 or len(words) > 7 or not re.search(r"[a-zA-Z]{2,}", kw):
        return True
    if kw.lower() in _GENERIC_STOPWORDS:
        return True
    if _NOISE_RE.search(kw):
        return True
    if source in ("github_trending", "github_recent_ai", "hn_show") and not re.search(
        r"\b(generator|calculator|converter|editor|maker|checker|detector|tester|solver|timer|game|puzzle|wiki|tool|chart|sheet|map|pdf|image|video|audio|ai)\b",
        kw,
        re.I,
    ):
        return True
    if source == "trends_rss" and not re.search(
        r"\b(game|wiki|guide|calculator|converter|generator|maker|editor|checker|test|quiz|solver|tool|timer|chart|map|code|codes|ai|app|download|puzzle|simulator)\b",
        kw,
        re.I,
    ):
        return True
    return False


def _dedup_key(keyword: str) -> str:
    norm = re.sub(r"\b(ai|trend|video|edit|online|free)\b", "", (keyword or "").lower())
    key = re.sub(r"[^a-z0-9]+", " ", norm).strip()
    return key or re.sub(r"[^a-z0-9]+", " ", (keyword or "").lower()).strip()


def _bare_head_candidate(raw_kw: str) -> str:
    cleaned = re.sub(
        r"\s+(?:game|online|free|app|tool|scanner|website|site|official)$",
        "",
        (raw_kw or "").strip(),
        flags=re.I,
    ).strip()
    return cleaned if len(cleaned) >= 4 and cleaned.lower() != raw_kw.lower() else ""


def _sparkline(series: list[int]) -> str:
    if not series:
        return ""
    bars = "▁▂▃▄▅▆▇█"
    hi = max(series)
    lo = min(series)
    if hi <= 0:
        return "▁" * len(series)
    span = max(1, hi - lo)
    return "".join(bars[min(7, int((v - lo) * 7 / span))] for v in series)


def _explain_unified_keyword(sig: dict[str, Any]) -> tuple[str, str]:
    kw = sig["keyword"]
    source = sig["primary_source"]
    st = sig.get("site_type") or ""
    meta = sig.get("raw_meta") or {}
    zh_name, desc_zh = explain_discovery_keyword(kw, site_type=st, source=source, meta=meta)

    ch_ids = sig.get("channels") or []
    if "ai_day0" in ch_ids and desc_zh.endswith("独立站/工具候选词"):
        zh_name = f"{kw} AI工具/模型"
        desc_zh = f"AI Day-0 情报捕获的新模型/产品词，用户想在线体验或生成 {sig.get('generic_term', kw)}"
    elif "viral_effects" in ch_ids and source == "makeviral_trending":
        zh_name = f"{kw} 病毒视频特效"
        desc_zh = f"MakeViral 爆款社媒视频/照片特效模板，用户想一键生成同款 {kw} 短视频"
    elif "directory_pool" in ch_ids:
        dir_name = meta.get("directory") or "AI目录"
        zh_name = zh_name if zh_name != kw else f"{kw} 新上架工具"
        desc_zh = f"来自 {dir_name} 新上架/推荐工具，对应需求词 `{sig.get('generic_term', kw)}`"
    elif "new_site_radar" in ch_ids:
        cat = meta.get("category") or "新站"
        title = meta.get("final_url") or sig.get("evidence_text", "")
        zh_name = zh_name if zh_name != kw else f"{kw} ({cat})"
        desc_zh = f"NewSiteRadar 收录新站（{cat}），解决 `{sig.get('generic_term', kw)}` 需求"
    return zh_name, desc_zh


def _load_state(path: Path) -> dict[str, Any]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"terms": {}}


def _save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _compute_composite_score(cand: dict[str, Any]) -> float:
    score = float(cand.get("heat_score") or 60)
    if cand.get("multi_channel"):
        score += 18.0
    score += float(cand.get("mod_rank") or 0) * 2.0
    if cand.get("manual_gap"):
        score += 6.0
    emd_live = int(cand.get("emd_live_count") or 0)
    if emd_live <= 2:
        score += 8.0
    elif emd_live >= 4:
        score -= 6.0

    avg_v = cand.get("ads_avg_monthly") or 0
    lat_v = cand.get("ads_latest_monthly") or 0
    max_v = max(int(avg_v), int(lat_v))
    if max_v > 0:
        score += min(30.0, math.log10(max_v + 1) * 7.5)
    breakout = float(cand.get("ads_breakout_ratio") or 0.0)
    if breakout >= 2.0 and max_v >= 200:
        score += 14.0
    elif breakout >= 1.3 and max_v >= 200:
        score += 7.0
    hi_bid = float(cand.get("ads_high_bid_usd") or 0.0)
    if hi_bid >= 0.5:
        score += min(8.0, hi_bid * 2.0)
    if cand.get("is_vacuum_term"):
        score += 12.0
    return round(score, 2)


def _summarize_serp_audit(
    kw: str,
    site_type: str,
    snap: SerpSnapshot,
    dr_map: dict[str, float | None],
) -> dict[str, Any]:
    """Produce concise Stage-3 SERP + DR feasibility summary."""
    items = snap.items or []
    tool_or_dedicated = 0
    mega_inner = 0
    forum_or_video = 0
    weakest_dom = ""
    weakest_dr: float | None = None

    for it in items[:10]:
        dom = registrable_domain(it.domain or it.url)
        dr_val = dr_map.get(dom)
        if isinstance(dr_val, (int, float)):
            if weakest_dr is None or float(dr_val) < weakest_dr:
                weakest_dr = float(dr_val)
                weakest_dom = dom
        elif not weakest_dom and dom and dom not in MEGA_DOMAINS:
            weakest_dom = dom

        if dom in LOCKED_SLOT_DOMAINS:
            forum_or_video += 1
        elif dom in MEGA_DOMAINS and not it.is_homepage:
            mega_inner += 1
        elif it.is_dedicated_page or it.is_homepage:
            tool_or_dedicated += 1
        else:
            mega_inner += 1

    dist_str = f"专题/工具{tool_or_dedicated} · 大站内页{mega_inner} · 论坛/视频{forum_or_video}"
    contestable = int(_estimate_contestable_slots(items) or 0)
    has_weak_slot = (weakest_dr is not None and weakest_dr <= 25) or contestable >= 3 or forum_or_video >= 2

    if snap.provider in ("none", "unconfigured") or not items:
        verdict = "未抓取SERP"
        gap = "SerpAPI 未配置或无结果"
    elif (weakest_dr is not None and weakest_dr <= 20) and contestable >= 3:
        verdict = "优先建站"
        gap = "首页存在低DR弱位/论坛席位，可做一键直达在线工具页"
    elif has_weak_slot:
        verdict = "可切入(工具/内页)"
        gap = "存在大站内页或UGC占位，可用垂直工具+模板聚合切入"
    elif contestable >= 1:
        verdict = "观察"
        gap = "竞争偏强，建议先用现有站内页测试转化"
    else:
        verdict = "放弃/红海"
        gap = "首页被高DR专业站占满，缺口较窄"

    return {
        "keyword": kw,
        "site_type": site_type,
        "serp_provider": snap.provider,
        "results_count": len(items),
        "homepage_distribution": dist_str,
        "weakest_competitor_domain": weakest_dom or "-",
        "weakest_competitor_dr": weakest_dr if weakest_dr is not None else "-",
        "contestable_slots": contestable,
        "forum_video_slots": forum_or_video,
        "core_gap": gap,
        "verdict": verdict,
    }


def run_unified_system(
    config: RadarConfig,
    *,
    channels: list[str] | None = None,
    skip_channels: list[str] | None = None,
    serp_top: int = 5,
    emd_top: int = 40,
    no_ads: bool = False,
    no_serp: bool = False,
    no_emd: bool = False,
    no_sync: bool = False,
    offline: bool = False,
    output_dir: Path | None = None,
    state_path: Path | None = None,
    registry: ChannelRegistry | None = None,
    channel_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute the full 3-stage unified keyword radar pipeline and write reports."""
    now_utc = datetime.now(UTC)
    today_str = now_utc.strftime("%Y-%m-%d")
    cutoff_7d_str = (now_utc - timedelta(days=7)).strftime("%Y-%m-%d")
    out_dir = Path(output_dir or config.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    st_path = Path(state_path or (out_dir / "radar_term_state.json"))

    seeds = load_seeds(config.seeds_path) if config.seeds_path.exists() else {}
    reg = registry or build_default_registry()
    all_specs = reg.list_specs()

    selected_set = set(c.strip() for c in channels if c.strip()) if channels else None
    skip_set = set(c.strip() for c in skip_channels if c.strip()) if skip_channels else set()

    config.db_path.parent.mkdir(parents=True, exist_ok=True)
    db = RadarDB(config.db_path)

    try:
        ctx = ChannelContext(
            config=config,
            seeds=seeds,
            db=db,
            offline=offline,
            now_utc=now_utc,
            options=dict(channel_options or {}),
        )

        # ==================== STAGE 1: Multi-Channel Collection ====================
        channel_results: list[ChannelResult] = []
        raw_by_channel: dict[str, list[ChannelSignal]] = {}
        noise_dropped_by_channel: Counter[str] = Counter()
        clean_kept_by_channel: Counter[str] = Counter()

        for spec in all_specs:
            cid = spec.channel_id
            if (selected_set is not None and cid not in selected_set) or cid in skip_set:
                channel_results.append(ChannelResult(
                    channel_id=cid,
                    channel_name=spec.display_name,
                    status="skipped",
                ))
                continue
            res = reg.run_channel(cid, ctx)
            channel_results.append(res)
            raw_by_channel[cid] = list(res.signals)

        # Cross-channel deduplication & noise filter
        merged: dict[str, dict[str, Any]] = {}
        channel_detail_rows: list[dict[str, Any]] = []

        for res in channel_results:
            cid = res.channel_id
            for sig in res.signals:
                kw_clean = re.sub(r"^(?:free|online|best)\s+", "", re.sub(r"\s+", " ", sig.keyword).strip(), flags=re.I).strip()
                if is_signal_noise(kw_clean, sig.source):
                    noise_dropped_by_channel[cid] += 1
                    continue
                clean_kept_by_channel[cid] += 1
                dkey = _dedup_key(kw_clean)
                if not dkey:
                    noise_dropped_by_channel[cid] += 1
                    continue
                st_hint = sig.site_type_hint
                if not st_hint:
                    cls_res = classify_site_type(kw_clean)[0]
                    st_hint = cls_res if cls_res in ("game", "tool", "guide") else "tool"

                if dkey not in merged:
                    merged[dkey] = {
                        "keyword": kw_clean,
                        "generic_term": sig.generic_term or derive_generic_term(kw_clean, cid, sig.modality, sig.evidence_text, st_hint),
                        "site_type": st_hint,
                        "primary_channel": cid,
                        "primary_channel_name": res.channel_name,
                        "primary_source": sig.source,
                        "channels": [cid],
                        "channel_names": [res.channel_name],
                        "sources": [sig.source],
                        "heat_score": int(sig.heat_score),
                        "heat_label": sig.heat_label,
                        "modality": sig.modality,
                        "mod_rank": int(sig.mod_rank),
                        "brand_warn": bool(sig.brand_warn),
                        "manual_gap": bool(sig.manual_gap),
                        "evidence_text": sig.evidence_text,
                        "evidence_url": sig.source_url,
                        "discovered_at": sig.discovered_at or now_utc.isoformat(),
                        "raw_meta": dict(sig.raw_meta),
                    }
                else:
                    m = merged[dkey]
                    if cid not in m["channels"]:
                        m["channels"].append(cid)
                        m["channel_names"].append(res.channel_name)
                    if sig.source not in m["sources"]:
                        m["sources"].append(sig.source)
                    if int(sig.heat_score) > int(m["heat_score"]):
                        m["heat_score"] = int(sig.heat_score)
                        m["heat_label"] = sig.heat_label
                        m["evidence_text"] = sig.evidence_text
                        m["evidence_url"] = sig.source_url or m["evidence_url"]
                    m["brand_warn"] = m["brand_warn"] or bool(sig.brand_warn)
                    m["manual_gap"] = m["manual_gap"] or bool(sig.manual_gap)

        candidates = list(merged.values())
        for c in candidates:
            c["multi_channel"] = len(c["channels"]) >= 2
            c["slug"] = clean_emd_slug(c["keyword"])
            zh_name, desc_zh = _explain_unified_keyword(c)
            c["keyword_zh"] = zh_name
            c["explanation_zh"] = desc_zh

        candidates.sort(key=lambda x: (-int(x["multi_channel"]), -x["heat_score"], -x["mod_rank"], x["keyword"]))

        # EMD 6-TLD Fast Check on Top N
        emd_results_by_slug: dict[str, dict[str, Any]] = {}
        emd_warnings: list[str] = []
        if not offline and not no_emd and candidates and emd_top > 0:
            emd_targets = candidates[:emd_top]
            unique_slugs = list(dict.fromkeys(c["slug"] for c in emd_targets if c["slug"]))
            checker = EmdChecker(user_agent=config.user_agent)
            for res in checker.check_many(unique_slugs, cutoff_7d_str=cutoff_7d_str):
                emd_results_by_slug[res["slug"]] = res
                emd_warnings.extend(res.get("warnings") or [])

        # Day-1 / Day-3 state tracking & Stage-1 tiering
        state = _load_state(st_path)
        terms_state = state.setdefault("terms", {})
        for c in candidates:
            emd = emd_results_by_slug.get(c["slug"]) or {
                "live_count": 0, "recent_7d": 0, "summary": "未检测", "live_tlds": [],
            }
            c["emd_live_count"] = int(emd.get("live_count") or 0)
            c["emd_recent_7d"] = int(emd.get("recent_7d") or 0)
            c["emd_summary"] = str(emd.get("summary") or "0/6 未抢注 (蓝海)")

            tkey = c["slug"] or c["keyword"].lower()
            st = terms_state.get(tkey)
            if not st:
                st = {"first_seen": today_str, "last_seen": today_str, "seen_count": 1}
                age_label = f"🆕 首日({today_str[5:]})"
            else:
                st["last_seen"] = today_str
                st["seen_count"] = int(st.get("seen_count") or 1) + 1
                days_old = (date.fromisoformat(today_str) - date.fromisoformat(st["first_seen"])).days
                age_label = (
                    f"🔁 第3天复读(首见{st['first_seen'][5:]})"
                    if days_old == 3
                    else f"持续{days_old}天(首见{st['first_seen'][5:]})"
                )
            terms_state[tkey] = st
            c["age_label"] = age_label

            if c["heat_score"] >= 80 or c["multi_channel"] or (c["manual_gap"] and c["heat_score"] >= 70):
                c["stage1_decision"] = "观察 ↓" if c["emd_live_count"] >= 4 else "优先"
            elif c["heat_score"] >= 65:
                c["stage1_decision"] = "观察"
            else:
                c["stage1_decision"] = "跳过"

        _save_state(st_path, state)

        # ==================== STAGE 2: Google Ads Batch Volume ====================
        ads_error: str | None = None
        ads_rows: list[dict[str, Any]] = []
        if not offline and not no_ads and candidates:
            try:
                ads_client = GoogleAdsClient.from_config(config)
                if ads_client.is_configured():
                    query_pool: list[str] = []
                    bare_map: dict[str, str] = {}
                    for c in candidates:
                        kw = c["keyword"]
                        query_pool.append(kw)
                        bare = _bare_head_candidate(kw)
                        if bare:
                            bare_map[kw.lower()] = bare
                            query_pool.append(bare)

                    resp = ads_client.fetch_historical_metrics(query_pool, detect_currency=True)
                    by_kw = resp.get("by_keyword") or {}
                    for c in candidates:
                        kw = c["keyword"]
                        row_orig = by_kw.get(kw.lower())
                        bare = bare_map.get(kw.lower(), "")
                        row_bare = by_kw.get(bare.lower()) if bare else None

                        def _vol_score(r: dict[str, Any] | None) -> int:
                            if not r:
                                return -1
                            st_v = analyze_monthly_volumes(
                                list(r.get("monthly_search_volumes") or []),
                                avg_monthly_searches=r.get("avg_monthly_searches"),
                            )
                            return int(st_v.get("latest_month_volume") or r.get("avg_monthly_searches") or 0)

                        chosen_query = kw
                        chosen_row = row_orig
                        if bare and row_bare and _vol_score(row_bare) > max(_vol_score(row_orig) * 2, _vol_score(row_orig) + 200):
                            chosen_query = bare
                            chosen_row = row_bare

                        if chosen_row:
                            avg_v = chosen_row.get("avg_monthly_searches")
                            monthly = list(chosen_row.get("monthly_search_volumes") or [])
                            st_v = analyze_monthly_volumes(monthly, avg_monthly_searches=avg_v)
                            series = [int(m.get("monthly_searches") or 0) for m in monthly[-12:]]
                            lat_v = st_v.get("latest_month_volume")
                            growth_pct = None
                            breakout_ratio = None
                            if series and series[0] > 0 and lat_v is not None:
                                growth_pct = round((lat_v - series[0]) * 100.0 / series[0], 1)
                            if avg_v and int(avg_v) > 0 and lat_v is not None:
                                breakout_ratio = round(lat_v / float(avg_v), 2)

                            c["ads_query"] = chosen_query
                            c["ads_avg_monthly"] = avg_v
                            c["ads_latest_monthly"] = lat_v
                            c["ads_growth_12m_pct"] = growth_pct
                            c["ads_breakout_ratio"] = breakout_ratio
                            c["ads_sparkline"] = _sparkline(series)
                            c["ads_low_bid_usd"] = chosen_row.get("low_top_of_page_bid_usd")
                            c["ads_high_bid_usd"] = chosen_row.get("high_top_of_page_bid_usd")
                            c["is_vacuum_term"] = (max(int(avg_v or 0), int(lat_v or 0)) == 0) and (
                                c["heat_score"] >= 75 or c["multi_channel"]
                            )
                        else:
                            c["ads_query"] = kw
                            c["ads_avg_monthly"] = None
                            c["ads_latest_monthly"] = None
                            c["ads_growth_12m_pct"] = None
                            c["ads_breakout_ratio"] = None
                            c["ads_sparkline"] = ""
                            c["ads_low_bid_usd"] = None
                            c["ads_high_bid_usd"] = None
                            c["is_vacuum_term"] = c["heat_score"] >= 75 or c["multi_channel"]
                else:
                    ads_error = "Google Ads not configured"
            except Exception as exc:
                ads_error = f"{type(exc).__name__}: {str(exc)[:140]}"

        for c in candidates:
            c.setdefault("ads_query", c["keyword"])
            c.setdefault("ads_avg_monthly", None)
            c.setdefault("ads_latest_monthly", None)
            c.setdefault("ads_growth_12m_pct", None)
            c.setdefault("ads_breakout_ratio", None)
            c.setdefault("ads_sparkline", "")
            c.setdefault("ads_low_bid_usd", None)
            c.setdefault("ads_high_bid_usd", None)
            c.setdefault("is_vacuum_term", c["heat_score"] >= 75 or c["multi_channel"])
            c["composite_score"] = _compute_composite_score(c)

            ads_rows.append({
                "keyword": c["keyword"],
                "ads_query": c["ads_query"],
                "keyword_zh": c["keyword_zh"],
                "channels": " + ".join(c["channels"]),
                "sparkline_12m": c["ads_sparkline"] or "-",
                "avg_monthly": c["ads_avg_monthly"],
                "latest_monthly": c["ads_latest_monthly"],
                "growth_12m_pct": c["ads_growth_12m_pct"],
                "breakout_ratio": c["ads_breakout_ratio"],
                "low_bid_usd": c["ads_low_bid_usd"],
                "high_bid_usd": c["ads_high_bid_usd"],
                "is_vacuum_term": bool(c["is_vacuum_term"]),
                "composite_score": c["composite_score"],
            })

        # ==================== STAGE 3: SerpAPI + Ahrefs DR Final Audit ====================
        ranked = sorted(candidates, key=lambda x: (-x["composite_score"], -x["heat_score"], x["keyword"]))
        selected_for_serp = ranked[: max(0, serp_top)] if (not offline and not no_serp and serp_top > 0) else []
        serp_selected_kws = {c["keyword"].lower() for c in selected_for_serp}
        serp_audits: list[dict[str, Any]] = []
        serp_error: str | None = None

        if selected_for_serp:
            serp_client = SerpClient(
                serper_api_key=config.serper_api_key,
                serpapi_key=config.serpapi_key,
                dataforseo_login=config.dataforseo_login,
                dataforseo_password=config.dataforseo_password,
                db=db,
                timeout=config.http_timeout,
            )
            ahrefs_client = AhrefsDrClient(
                api_key=config.ahrefs_api_key,
                db=db,
                timeout=config.http_timeout,
                user_agent=config.user_agent,
            )
            if not (config.serper_api_key or config.serpapi_key or (config.dataforseo_login and config.dataforseo_password)):
                serp_error = "No SERP provider configured (SERPAPI_KEY / SERPER_API_KEY)"
            else:
                for c in selected_for_serp:
                    kw = c["ads_query"] if (c.get("ads_avg_monthly") or 0) > 0 else c["keyword"]
                    try:
                        snap = serp_client.search(kw, country="US", language="en", use_cache=True, num_results=10, enrich_domain_age=False)
                        domains = [registrable_domain(it.domain or it.url) for it in (snap.items or [])[:10]]
                        dr_map = ahrefs_client.fetch_batch([d for d in domains if d], use_cache=True)
                        audit_row = _summarize_serp_audit(kw, c["site_type"], snap, dr_map)
                        audit_row["original_keyword"] = c["keyword"]
                        audit_row["keyword_zh"] = c["keyword_zh"]
                        audit_row["composite_score"] = c["composite_score"]
                        audit_row["ads_avg_monthly"] = c["ads_avg_monthly"]
                        audit_row["ads_latest_monthly"] = c["ads_latest_monthly"]
                        serp_audits.append(audit_row)
                    except Exception as exc:
                        serp_audits.append({
                            "keyword": kw,
                            "original_keyword": c["keyword"],
                            "keyword_zh": c["keyword_zh"],
                            "site_type": c["site_type"],
                            "serp_provider": "error",
                            "results_count": 0,
                            "homepage_distribution": "-",
                            "weakest_competitor_domain": "-",
                            "weakest_competitor_dr": "-",
                            "contestable_slots": 0,
                            "forum_video_slots": 0,
                            "core_gap": f"SERP error: {type(exc).__name__}",
                            "verdict": "待复核",
                            "composite_score": c["composite_score"],
                            "ads_avg_monthly": c["ads_avg_monthly"],
                            "ads_latest_monthly": c["ads_latest_monthly"],
                        })

        # ==================== STAGE 4: Channel Scorecard ====================
        ads_hits_by_ch: Counter[str] = Counter()
        serp_hits_by_ch: Counter[str] = Counter()
        for c in candidates:
            has_ads_vol = max(int(c.get("ads_avg_monthly") or 0), int(c.get("ads_latest_monthly") or 0)) > 0
            is_serp = c["keyword"].lower() in serp_selected_kws
            for ch in c["channels"]:
                if has_ads_vol:
                    ads_hits_by_ch[ch] += 1
                if is_serp:
                    serp_hits_by_ch[ch] += 1

        scorecard: list[dict[str, Any]] = []
        for res in channel_results:
            cid = res.channel_id
            scorecard.append({
                "channel_id": cid,
                "channel_name": res.channel_name,
                "status": res.status,
                "duration_s": res.duration_s,
                "raw_count": len(res.signals),
                "dropped_noise": int(noise_dropped_by_channel.get(cid, 0)),
                "clean_count": int(clean_kept_by_channel.get(cid, 0)),
                "ads_hit_count": int(ads_hits_by_ch.get(cid, 0)),
                "serp_selected_count": int(serp_hits_by_ch.get(cid, 0)),
                "warnings": " | ".join(res.warnings) if res.warnings else "",
            })

        # Build per-channel detail rows
        for c in candidates:
            channel_detail_rows.append({
                "stage1_decision": c["stage1_decision"],
                "keyword": c["keyword"],
                "keyword_zh": c["keyword_zh"],
                "explanation_zh": c["explanation_zh"],
                "generic_term": c["generic_term"],
                "modality": c["modality"] + (" ⚡" if c["manual_gap"] else ""),
                "brand_warn": "⚠" if c["brand_warn"] else "",
                "channels": " + ".join(c["channels"]),
                "age_label": c["age_label"],
                "heat_label": c["heat_label"],
                "heat_score": c["heat_score"],
                "emd_summary": c["emd_summary"],
                "ads_avg_monthly": c["ads_avg_monthly"],
                "ads_latest_monthly": c["ads_latest_monthly"],
                "composite_score": c["composite_score"],
                "evidence_text": c["evidence_text"],
                "evidence_url": c["evidence_url"],
            })

        # ==================== Write Local Reports ====================
        artifacts = _write_reports(
            out_dir=out_dir,
            today_str=today_str,
            candidates=candidates,
            channel_detail_rows=channel_detail_rows,
            ads_rows=ads_rows,
            serp_audits=serp_audits,
            scorecard=scorecard,
            ads_error=ads_error,
            serp_error=serp_error,
            emd_warnings=emd_warnings,
        )

        # ==================== Google Sheets Sync ====================
        sheet_sync: dict[str, Any] = {"synced": False}
        if not offline and not no_sync and config.google_sheets_id and config.google_sheets_token_path:
            sheet_sync = _sync_unified_sheets(
                config=config,
                today_str=today_str,
                candidates=candidates,
                channel_detail_rows=channel_detail_rows,
                ads_rows=ads_rows,
                serp_audits=serp_audits,
                scorecard=scorecard,
            )

        return {
            "command": "system-run",
            "date_utc": today_str,
            "channels_run": len([r for r in channel_results if r.status != "skipped"]),
            "raw_total": sum(len(r.signals) for r in channel_results),
            "clean_total": len(candidates),
            "ads_with_volume": sum(1 for r in ads_rows if max(int(r.get("avg_monthly") or 0), int(r.get("latest_monthly") or 0)) > 0),
            "vacuum_terms": sum(1 for r in ads_rows if r.get("is_vacuum_term")),
            "serp_audited": len(serp_audits),
            "ads_error": ads_error,
            "serp_error": serp_error,
            "scorecard": scorecard,
            "ads_sample": ads_rows[:10],
            "serp_audits": serp_audits,
            "artifacts": artifacts,
            "sheet_sync": sheet_sync,
        }
    finally:
        db.close()


def _write_csv(path: Path, headers: list[str], rows: list[list[Any]]) -> str:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
    return str(path)


def _write_reports(
    *,
    out_dir: Path,
    today_str: str,
    candidates: list[dict[str, Any]],
    channel_detail_rows: list[dict[str, Any]],
    ads_rows: list[dict[str, Any]],
    serp_audits: list[dict[str, Any]],
    scorecard: list[dict[str, Any]],
    ads_error: str | None,
    serp_error: str | None,
    emd_warnings: list[str],
) -> dict[str, str]:
    md_path = out_dir / f"unified_radar_{today_str}.md"
    ch_csv = out_dir / f"unified_radar_{today_str}_channels.csv"
    ads_csv = out_dir / f"unified_radar_{today_str}_ads.csv"
    serp_csv = out_dir / f"unified_radar_{today_str}_serp.csv"
    sc_csv = out_dir / f"unified_radar_{today_str}_scorecard.csv"
    json_path = out_dir / f"unified_radar_{today_str}.json"

    _write_csv(
        ch_csv,
        ["阶段1决策", "关键词", "中文名称", "词义/用途说明", "通用需求词", "模态/缺口", "品牌风险", "来源渠道", "新词追踪", "热度信号", "EMD抢注快检", "综合分", "依据原文", "来源链接"],
        [
            [
                r["stage1_decision"], r["keyword"], r["keyword_zh"], r["explanation_zh"],
                r["generic_term"], r["modality"], r["brand_warn"], r["channels"],
                r["age_label"], r["heat_label"], r["emd_summary"], r["composite_score"],
                r["evidence_text"], r["evidence_url"],
            ]
            for r in channel_detail_rows
        ],
    )
    _write_csv(
        ads_csv,
        ["关键词", "核量查询词", "中文名称", "来源渠道", "12个月趋势", "月均搜索", "最新月搜", "12m增长率(%)", "爆发倍数", "低位出价(USD)", "高位出价(USD)", "新词真空期", "综合分"],
        [
            [
                r["keyword"], r["ads_query"], r["keyword_zh"], r["channels"], r["sparkline_12m"],
                r["avg_monthly"], r["latest_monthly"], r["growth_12m_pct"], r["breakout_ratio"],
                r["low_bid_usd"], r["high_bid_usd"], "是" if r["is_vacuum_term"] else "否", r["composite_score"],
            ]
            for r in ads_rows
        ],
    )
    _write_csv(
        serp_csv,
        ["终审词", "原始词", "中文名称", "站型", "SERP源", "首页分布", "最弱占位域名", "最弱DR", "可争席位", "论坛/视频席位", "核心功能缺口", "建站可行性结论"],
        [
            [
                r["keyword"], r.get("original_keyword", ""), r.get("keyword_zh", ""), r["site_type"],
                r["serp_provider"], r["homepage_distribution"], r["weakest_competitor_domain"],
                r["weakest_competitor_dr"], r["contestable_slots"], r["forum_video_slots"],
                r["core_gap"], r["verdict"],
            ]
            for r in serp_audits
        ],
    )
    _write_csv(
        sc_csv,
        ["通道ID", "通道名称", "状态", "耗时(s)", "原始信号数", "去噪剔除", "保留词数", "Ads有量命中", "入选SERP终审", "告警详情"],
        [
            [
                s["channel_id"], s["channel_name"], s["status"], s["duration_s"],
                s["raw_count"], s["dropped_noise"], s["clean_count"],
                s["ads_hit_count"], s["serp_selected_count"], s["warnings"],
            ]
            for s in scorecard
        ],
    )

    # Render Markdown comprehensive report
    md: list[str] = [
        f"# 统一找词雷达三段式漏斗日报｜{today_str} UTC",
        "",
        f"> **漏斗总览**：全渠道保留 **{len(candidates)}** 词 → Google Ads 核量命中 **{sum(1 for r in ads_rows if max(int(r.get('avg_monthly') or 0), int(r.get('latest_monthly') or 0)) > 0)}** 词（含高敏真空新词 **{sum(1 for r in ads_rows if r.get('is_vacuum_term'))}** 词）→ SerpAPI + DR 终审 **{len(serp_audits)}** 词",
        "",
        "## 一、《通道能力持续迭代面板》(Channel Scorecard)",
        "",
        "| 通道 | 状态 | 耗时(s) | 原始 | 去噪 | 保留 | Ads有量 | 入选SERP | 告警 |",
        "| :--- | :-: | -: | -: | -: | -: | -: | -: | :--- |",
    ]
    for s in scorecard:
        md.append(
            f"| {s['channel_name']} (`{s['channel_id']}`) | {s['status']} | {s['duration_s']} | {s['raw_count']} | {s['dropped_noise']} | {s['clean_count']} | {s['ads_hit_count']} | {s['serp_selected_count']} | {s['warnings'] or '-'} |"
        )

    md += [
        "",
        "## 二、《SerpAPI + Ahrefs DR 终审明细》",
        "",
    ]
    if serp_error:
        md.append(f"> ⚠ SERP 阶段告警：{serp_error}")
    elif not serp_audits:
        md.append("> 本轮未执行 SerpAPI 终审（可能设置了 `--no-serp` 或 `--serp-top 0`）。")
    else:
        md += [
            "| 终审关键词 | 中文名 | 首页分布 | 最弱占位者(DR) | 可争席位 | 核心功能缺口 | 建站可行性结论 |",
            "| :--- | :--- | :--- | :--- | :-: | :--- | :-: |",
        ]
        for r in serp_audits:
            md.append(
                f"| `{r['keyword']}` | {r.get('keyword_zh', '')} | {r['homepage_distribution']} | {r['weakest_competitor_domain']} (DR:{r['weakest_competitor_dr']}) | {r['contestable_slots']} | {r['core_gap']} | **{r['verdict']}** |"
            )

    md += [
        "",
        "## 三、《Google Ads 核量明细》(Top 50 按综合分排序)",
        "",
    ]
    if ads_error:
        md.append(f"> ⚠ Google Ads 核量告警：{ads_error}")
    md += [
        "| 关键词 | 核量词 | 中文名 | 12m趋势 | 月均 | 最新月 | 12m增长% | 爆发倍数 | 顶部出价(USD) | 真空期 | 综合分 |",
        "| :--- | :--- | :--- | :--- | -: | -: | -: | -: | :--- | :-: | -: |",
    ]
    ads_sorted = sorted(ads_rows, key=lambda x: (-float(x["composite_score"]), x["keyword"]))
    for r in ads_sorted[:50]:
        bid_str = (
            f"${r['low_bid_usd']}~${r['high_bid_usd']}"
            if r["low_bid_usd"] is not None or r["high_bid_usd"] is not None
            else "-"
        )
        md.append(
            f"| `{r['keyword']}` | `{r['ads_query']}` | {r['keyword_zh']} | {r['sparkline_12m']} | "
            f"{r['avg_monthly'] if r['avg_monthly'] is not None else '-'} | "
            f"{r['latest_monthly'] if r['latest_monthly'] is not None else '-'} | "
            f"{r['growth_12m_pct'] if r['growth_12m_pct'] is not None else '-'} | "
            f"{r['breakout_ratio'] if r['breakout_ratio'] is not None else '-'} | "
            f"{bid_str} | {'✅' if r['is_vacuum_term'] else '-'} | {r['composite_score']} |"
        )

    md += [
        "",
        "## 四、《分渠道找词明细》(含中文释义与EMD快检，Top 60)",
        "",
        "| 决策 | 关键词 | 中文名与词义/用途 | 通用需求词 | 模态 | 来源渠道 | 热度 | EMD快检 | 来源 |",
        "| :-: | :--- | :--- | :--- | :-: | :--- | :--- | :--- | :-: |",
    ]
    for r in channel_detail_rows[:60]:
        link = f"[原文]({r['evidence_url']})" if r["evidence_url"] else "-"
        warn = f"{r['brand_warn']} " if r["brand_warn"] else ""
        md.append(
            f"| **{r['stage1_decision']}** | {warn}`{r['keyword']}` | **{r['keyword_zh']}**：{r['explanation_zh']} | `{r['generic_term']}` | {r['modality']} | {r['channels']} | {r['heat_label']} | {r['emd_summary']} | {link} |"
        )

    if emd_warnings:
        uniq_emd_w = list(dict.fromkeys(emd_warnings))[:10]
        md += ["", "### EMD RDAP 告警摘要"] + [f"- {w}" for w in uniq_emd_w]

    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    json_path.write_text(
        json.dumps(
            {
                "date_utc": today_str,
                "scorecard": scorecard,
                "serp_audits": serp_audits,
                "ads_rows": ads_rows,
                "channel_detail_rows": channel_detail_rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "markdown": str(md_path),
        "channels_csv": str(ch_csv),
        "ads_csv": str(ads_csv),
        "serp_csv": str(serp_csv),
        "scorecard_csv": str(sc_csv),
        "json": str(json_path),
    }


def _sync_unified_sheets(
    *,
    config: RadarConfig,
    today_str: str,
    candidates: list[dict[str, Any]],
    channel_detail_rows: list[dict[str, Any]],
    ads_rows: list[dict[str, Any]],
    serp_audits: list[dict[str, Any]],
    scorecard: list[dict[str, Any]],
) -> dict[str, Any]:
    """Sync multi-detail tables to Google Sheets `AI协作` without touching unrelated tabs."""
    if not config.google_sheets_id or not config.google_sheets_token_path:
        return {"synced": False, "reason": "Google Sheets not configured"}
    try:
        sync = GoogleSheetsSync(config.google_sheets_id, config.google_sheets_token_path)
        # 1. Sync to `找词雷达池`
        raw_sigs = [
            RawSignal(
                keyword=c["keyword"],
                source=c["primary_source"],
                site_type_hint=c["site_type"],
                source_url=c["evidence_url"],
                discovered_at=c["discovered_at"],
                raw_meta={
                    **c["raw_meta"],
                    "keyword_zh": c["keyword_zh"],
                    "explanation_zh": c["explanation_zh"],
                    "avg_monthly_searches": c.get("ads_avg_monthly"),
                    "latest_month_searches": c.get("ads_latest_monthly"),
                    "low_top_of_page_bid_usd": c.get("ads_low_bid_usd"),
                    "high_top_of_page_bid_usd": c.get("ads_high_bid_usd"),
                    "status": f"{c['stage1_decision']} | {c['emd_summary']}",
                },
            )
            for c in candidates
        ]
        pool_res = sync.sync_discovery_signals(raw_sigs)

        # 2. Sync to `新词雷达-决策表` (V2 compatibility tab)
        v2_headers = ["扫描日期", "决策档位", "新词名称", "对应通用需求词", "类型", "模态/缺口", "来自(信源通道)", "新词追踪", "热度信号", "EMD抢注快检(6后缀)", "依据原文", "来源链接"]
        v2_rows = [
            [
                today_str,
                r["stage1_decision"],
                r["keyword"],
                r["generic_term"],
                (f"⚠ " if r["brand_warn"] else "") + r["keyword_zh"],
                r["modality"],
                r["channels"],
                r["age_label"],
                r["heat_label"],
                r["emd_summary"],
                r["evidence_text"],
                r["evidence_url"],
            ]
            for r in channel_detail_rows[:60]
        ]
        v2_res = sync.upsert_tab_rows("新词雷达-决策表", v2_headers, v2_rows, key_col_idx=2)

        # 3. Sync `Ads核量明细`
        ads_headers = ["日期", "关键词", "核量查询词", "中文名称", "12m趋势", "月均搜索", "最新月搜", "12m增长%", "爆发倍数", "低位出价USD", "高位出价USD", "真空期", "综合分"]
        ads_sheet_rows = [
            [
                today_str, r["keyword"], r["ads_query"], r["keyword_zh"], r["sparkline_12m"],
                "" if r["avg_monthly"] is None else r["avg_monthly"],
                "" if r["latest_monthly"] is None else r["latest_monthly"],
                "" if r["growth_12m_pct"] is None else r["growth_12m_pct"],
                "" if r["breakout_ratio"] is None else r["breakout_ratio"],
                "" if r["low_bid_usd"] is None else r["low_bid_usd"],
                "" if r["high_bid_usd"] is None else r["high_bid_usd"],
                "是" if r["is_vacuum_term"] else "否",
                r["composite_score"],
            ]
            for r in sorted(ads_rows, key=lambda x: (-float(x["composite_score"]), x["keyword"]))[:80]
        ]
        ads_res = sync.upsert_tab_rows("Ads核量明细", ads_headers, ads_sheet_rows, key_col_idx=1)

        # 4. Sync `Serp终审明细`
        serp_res: dict[str, Any] = {}
        if serp_audits:
            serp_headers = ["日期", "终审词", "中文名称", "站型", "SERP源", "首页分布", "最弱占位域名", "最弱DR", "可争席位", "核心功能缺口", "建站可行性结论"]
            serp_sheet_rows = [
                [
                    today_str, r["keyword"], r.get("keyword_zh", ""), r["site_type"], r["serp_provider"],
                    r["homepage_distribution"], r["weakest_competitor_domain"], r["weakest_competitor_dr"],
                    r["contestable_slots"], r["core_gap"], r["verdict"],
                ]
                for r in serp_audits
            ]
            serp_res = sync.upsert_tab_rows("Serp终审明细", serp_headers, serp_sheet_rows, key_col_idx=1)

        # 5. Sync `通道健康面板`
        sc_headers = ["日期", "通道ID", "通道名称", "状态", "耗时(s)", "原始信号", "去噪剔除", "保留词数", "Ads有量", "入选SERP", "告警详情"]
        sc_rows = [
            [
                today_str, s["channel_id"], s["channel_name"], s["status"], s["duration_s"],
                s["raw_count"], s["dropped_noise"], s["clean_count"],
                s["ads_hit_count"], s["serp_selected_count"], s["warnings"],
            ]
            for s in scorecard
        ]
        sc_res = sync.upsert_tab_rows("通道健康面板", sc_headers, sc_rows, key_col_idx=1)

        return {
            "synced": True,
            "tabs": {
                "找词雷达池": pool_res,
                "新词雷达-决策表": v2_res,
                "Ads核量明细": ads_res,
                "Serp终审明细": serp_res,
                "通道健康面板": sc_res,
            },
        }
    except Exception as exc:
        return {"synced": False, "error": f"{type(exc).__name__}: {str(exc)[:180]}"}
