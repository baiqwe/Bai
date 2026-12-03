"""Carry research evidence from discovery through report export."""

from .models import KeywordScore, SerpSnapshot

FIELDS = (
    "discovery_method", "demand_evidence", "demand_source_url", "ranking_tool_pages",
    "serp_observation", "missing_feature_gap", "verified_gaps", "unverified_assumptions",
    "next_step_action", "search_locale",
)


def research_fields(record):
    return {key: record[key] for key in FIELDS if key in record}


def enrich(score: KeywordScore, signals: list[dict], serp: SerpSnapshot | None):
    methods = []
    for signal in signals:
        source = signal["source"]
        meta = signal["raw_meta"]
        method = {
            "community_pain_point": "社区求助", "community_reddit": "社区求助",
            "sitemap_watcher": meta.get("observation", "sitemap 页面线索"),
            "combo_loop": "竞品内页", "autocomplete_matrix": "词根联想",
        }.get(source, source)
        if method not in methods:
            methods.append(method)
        quote = meta.get("demand_evidence")
        if quote and not score.demand_evidence:
            score.demand_evidence = quote
            score.demand_source_url = signal["source_url"]
        if meta.get("missing_feature_gap") and not score.missing_feature_gap:
            score.missing_feature_gap = meta["missing_feature_gap"]
    score.discovery_method = "、".join(methods)
    if not score.demand_source_url and not score.demand_evidence:
        score.demand_source_url = next((s["source_url"] for s in signals if s["source_url"]), "")
    if serp:
        score.search_locale = f"{serp.country}/{serp.language}"
    if serp and serp.items:
        score.ranking_tool_pages = [
            {"url": item.url, "title": item.title, "position": str(item.position)}
            for item in serp.items if item.detected_intent == "online_tool"
        ]
        score.serp_observation = f"{serp.provider} 返回 {len(serp.items)} 条结果，按标题和摘要识别出 {len(score.ranking_tool_pages)} 个工具页。"
    else:
        score.serp_observation = f"缺少自然搜索结果（{serp.provider if serp else '无快照'}）"
    if not score.demand_evidence:
        score.unverified_assumptions.append("需用独立需求来源交叉验证")
    score.unverified_assumptions.append(score.missing_feature_gap or "具体功能缺口待实测")
    score.next_step_action = "实测排名工具能否满足需求" if score.ranking_tool_pages else "核查目标地区首页和同义查询"


def evidence_lines(score):
    pages = [page.get("url", "") for page in score.ranking_tool_pages]
    return [
        f"- 发现方式：{score.discovery_method or '未记录'}",
        f"- 需求或来源：{score.demand_evidence or '暂无需求原话'} {score.demand_source_url}".rstrip(),
        f"- 搜索结果（{score.search_locale}）：{score.serp_observation or '未记录'}",
        f"- 排名工具页：{'、'.join(pages) or '暂无记录'}",
        f"- 可补功能：{score.missing_feature_gap or '待核实'}",
        f"- 已验证缺口：{'、'.join(score.verified_gaps) or '暂无记录'}",
        f"- 待验证：{'、'.join(score.unverified_assumptions) or '暂无记录'}",
        f"- 下一步：{score.next_step_action or '补充证据'}",
    ]
