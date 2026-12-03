"""Sync Keyword Discovery & Keyword Auditor results to Google Sheets (pure Python stdlib).

Reuses the existing auto-refreshing OAuth token (e.g. google_sheets_token.json)
and upserts into two dedicated tabs without touching any existing tabs:
  - 找词雷达池 (Discovery pool, deduplicated by keyword)
  - 关键词审核结果 (26-dim + Ahrefs DR audit results, deduplicated by keyword)
"""

from __future__ import annotations

from datetime import UTC, datetime
import json
import os
from pathlib import Path
from typing import Any
from urllib import error, parse, request

DISCOVERY_TAB = "找词雷达池"
AUDIT_TAB = "关键词审核结果"

DISCOVERY_HEADERS = [
    "发现日期",
    "关键词",
    "关键词中文",
    "词义/场景简述",
    "站型",
    "来源渠道",
    "关联域名",
    "域名注册日",
    "规划师月均",
    "规划师最新月",
    "顶部出价(USD)",
    "来源链接",
    "状态/备注",
]

_SOURCE_LABELS: dict[str, str] = {
    "backlink_comment_radar": "博客评论外链池",
    "pubspy_publisher_cluster": "AdSense高产站长集群",
    "pubspy_watcher": "PubSpy新站榜",
    "pubspy": "PubSpy新站榜",
    "trends_root_rising": "Google Trends 51词根",
    "trends_rss": "Google Trends热榜",
    "roblox_trending": "Roblox飙升新游",
    "steam_trending": "Steam新热游戏",
    "knowyourmeme_trending": "KnowYourMeme新梗",
    "sitemap_diff": "对标站Sitemap监控",
    "combo_loop": "竞品套娃反查",
    "hn_show": "HN Show新品",
    "community_pain_point": "社区痛点需求",
    "github_recent_ai": "GitHub新AI工具",
    "github_trending": "GitHub趋势",
    "huggingface_spaces": "HuggingFace工具",
}

_SITE_TYPE_LABELS: dict[str, str] = {
    "tool": "工具站",
    "game": "游戏站",
    "guide": "攻略/Wiki站",
}

_WORD_GLOSSARY: dict[str, str] = {
    "calculator": "计算器", "calculators": "计算器",
    "generator": "生成器", "maker": "制作器", "creator": "生成器",
    "converter": "转换器", "editor": "编辑器", "checker": "检测器",
    "detector": "检测器", "tester": "测试器", "solver": "求解器",
    "helper": "助手", "scanner": "扫描器", "viewer": "查看器",
    "downloader": "下载器", "translator": "翻译器", "interpreter": "解梦/解析器",
    "analyzer": "分析器", "tracker": "追踪器", "timer": "计时器",
    "calendar": "日历", "worksheet": "练习表", "sheet": "练习纸/表格",
    "puzzle": "益智解谜", "game": "小游戏", "games": "游戏",
    "simulator": "模拟器", "sim": "模拟器", "wiki": "攻略百科",
    "guide": "攻略指南", "codes": "兑换码", "answers": "每日答案",
    "hints": "每日提示", "unlimited": "无限模式", "online": "在线",
    "free": "免费", "ai": "AI", "photo": "照片", "image": "图片",
    "video": "视频", "audio": "音频", "reverse": "倒放/反转",
    "face": "人脸/颜值", "shape": "脸型", "rating": "评分", "scale": "分级测试",
    "tattoo": "纹身", "dream": "解梦", "arrow": "箭头", "anagram": "字谜",
    "concrete": "混凝土", "vat": "增值税", "screen": "屏幕", "white": "纯白",
    "qr": "二维码", "code": "码", "blurry": "模糊", "chinese": "中文/汉字",
    "character": "字符/汉字", "practice": "练习", "study": "学习",
    "advent": "圣诞倒数日历", "friends": "好友", "cupcake": "纸杯蛋糕",
    "word": "猜词", "middle": "中间词", "daily": "每日", "test": "测试",
    "quiz": "趣味测试", "chart": "图表", "map": "地图", "normal": "法线贴图",
    "symbol": "符号", "symbols": "符号", "clipboard": "剪贴板",
    "water": "热水器", "heater": "加热器", "age": "年龄/年限",
    "storybook": "绘本", "dance": "跳舞", "swap": "换脸/换角色",
    "svg": "SVG矢量图", "stl": "3D打印STL", "heic": "HEIC图片", "jpg": "JPG图片",
    "ads": "广告", "roblox": "Roblox", "solitaire": "纸牌接龙", "spider": "蜘蛛纸牌",
}


def explain_discovery_keyword(
    keyword: str,
    site_type: str = "",
    source: str = "",
    meta: dict[str, Any] | None = None,
) -> tuple[str, str]:
    """Return (chinese_name, brief_explanation) for a discovered keyword."""
    meta = meta or {}
    if meta.get("keyword_zh") and meta.get("explanation_zh"):
        return str(meta["keyword_zh"]), str(meta["explanation_zh"])

    kw = keyword.strip()
    tokens = [t.lower() for t in kw.replace("-", " ").split() if t]
    zh_parts = [_WORD_GLOSSARY[t] for t in tokens if t in _WORD_GLOSSARY]
    # Deduplicate consecutive identical translations
    dedup_zh: list[str] = []
    for p in zh_parts:
        if not dedup_zh or dedup_zh[-1] != p:
            dedup_zh.append(p)

    src_label = _SOURCE_LABELS.get(source, source or "多源雷达")
    st_label = _SITE_TYPE_LABELS.get(site_type, "独立站")
    title = str(meta.get("title") or "").strip()

    if source == "roblox_trending":
        base = kw[:-5].strip() if kw.lower().endswith(" wiki") else kw
        players = meta.get("player_count")
        zh_name = f"{base} Roblox攻略百科"
        desc = f"Roblox 飙升新游《{base}》攻略/兑换码词" + (f"（当前实时在线 {players:,} 人）" if players else "")
        return zh_name, desc
    if source == "steam_trending":
        base = kw[:-5].strip() if kw.lower().endswith(" wiki") else kw
        zh_name = f"{base} Steam攻略百科"
        desc = f"Steam 近期热销/新品游戏《{base}》攻略与百科查询词"
        return zh_name, desc
    if source == "knowyourmeme_trending":
        zh_name = f"{kw}（海外热梗）"
        desc = "KnowYourMeme 近14天新冒头海外病毒梗/文化词，可观察是否衍生测试/小游戏需求"
        return zh_name, desc

    if dedup_zh:
        zh_name = "".join(dedup_zh[:4])
        if len(dedup_zh) < len(tokens) and len(tokens) <= 4:
            # Keep untranslated proper noun prefix for clarity (e.g. "perceptle 每日小游戏")
            unknown = [t for t in kw.split() if t.lower() not in _WORD_GLOSSARY]
            if unknown and len(unknown) <= 2:
                zh_name = f"{' '.join(unknown)} {zh_name}"
    else:
        zh_name = f"{kw}（{st_label}新词）"

    if title and len(title) >= 6:
        short_title = title[:55] + ("…" if len(title) > 55 else "")
        desc = f"{st_label}需求（{src_label}），对手首页定位：{short_title}"
    elif source == "trends_root_rising":
        root_word = meta.get("root") or ""
        desc = f"Google Trends 51词根（{root_word}）飙升相关词，面向{st_label}场景" if root_word else f"Google Trends 飙升工具/需求词（{st_label}）"
    elif source == "trends_rss":
        desc = f"Google Trends 实时热榜词，需关注是否为可承接的{st_label}需求"
    elif source in ("backlink_comment_radar", "pubspy_publisher_cluster", "pubspy", "pubspy_watcher"):
        dom = meta.get("domain") or ""
        desc = f"同行新站正在铺链推广的{st_label}词" + (f"（样本站 {dom}）" if dom else "")
    else:
        desc = f"来自{src_label}的{st_label}候选词"
    return zh_name, desc

AUDIT_HEADERS = [
    "审核日期",
    "关键词",
    "路线",
    "结论",
    "加权总分",
    "触发否决",
    "规划师月均/最新月",
    "顶部出价(USD)",
    "最弱占位者(#12含DR)",
    "可争席位(#14)",
    "对手收钱(#24)",
    "自然外链预算",
    "目录外链预算",
    "目标挤掉位次",
    "未查/待补项",
]

_VERDICT_LABELS = {
    "do_first": "先做",
    "second_tier": "第二档(能打但难)",
    "practice": "新词练手",
    "pending": "待定",
    "do_not_touch": "不做",
}

_VERDICT_ORDER = {
    "先做": 0,
    "第二档(能打但难)": 1,
    "新词练手": 2,
    "待定": 3,
    "不做": 4,
}


class GoogleSheetsSync:
    """Pure-stdlib Google Sheets v4 sync client with OAuth auto-refresh and row upsert."""

    def __init__(
        self,
        sheet_id: str,
        token_path: str | Path,
        timeout: int = 25,
        user_agent: str = "KeywordRadar/1.0",
    ) -> None:
        self.sheet_id = (sheet_id or "").strip()
        self.token_path = Path(token_path).expanduser() if token_path else None
        self.timeout = timeout
        self.user_agent = user_agent
        self._access_token: str = ""

    @property
    def configured(self) -> bool:
        return bool(self.sheet_id and self.token_path is not None and self.token_path.exists())

    def get_access_token(self, force_refresh: bool = False) -> str:
        if self._access_token and not force_refresh:
            return self._access_token
        if not self.configured or self.token_path is None:
            raise RuntimeError("Google Sheets sync is not configured (missing sheet_id or token file).")
        tok = json.loads(self.token_path.read_text(encoding="utf-8"))
        data = parse.urlencode({
            "client_id": tok["client_id"],
            "client_secret": tok["client_secret"],
            "refresh_token": tok["refresh_token"],
            "grant_type": "refresh_token",
        }).encode("utf-8")
        req = request.Request(
            tok.get("token_uri", "https://oauth2.googleapis.com/token"),
            data=data,
            headers={"User-Agent": self.user_agent, "Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with request.urlopen(req, timeout=min(self.timeout, 15)) as resp:
            new_tok = json.loads(resp.read().decode("utf-8"))
        access = str(new_tok.get("access_token") or "").strip()
        if not access:
            raise RuntimeError("Google OAuth refresh returned no access_token.")
        tok["access_token"] = access
        if new_tok.get("expires_in"):
            tok["expires_in"] = new_tok["expires_in"]
        try:
            self.token_path.write_text(json.dumps(tok, indent=2), encoding="utf-8")
            os.chmod(self.token_path, 0o600)
        except OSError:
            pass
        self._access_token = access
        return access

    def _api_call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        token = self.get_access_token()
        url = f"https://sheets.googleapis.com/v4/spreadsheets/{self.sheet_id}{path}"
        headers = {"Authorization": f"Bearer {token}", "User-Agent": self.user_agent}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        req = request.Request(url, data=data, headers=headers, method=method)
        try:
            with request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")[:300]
            exc.close()
            raise RuntimeError(f"Google Sheets API {method} {path} failed ({exc.code}): {detail}") from None

    def ensure_tabs(self, tab_names: list[str]) -> dict[str, int]:
        meta = self._api_call("GET", "?fields=sheets.properties")
        existing = {
            str(s["properties"]["title"]): int(s["properties"]["sheetId"])
            for s in (meta.get("sheets") or [])
            if isinstance(s, dict) and "properties" in s
        }
        reqs = [{"addSheet": {"properties": {"title": name}}} for name in tab_names if name not in existing]
        if reqs:
            res = self._api_call("POST", ":batchUpdate", {"requests": reqs})
            for reply in res.get("replies") or []:
                if isinstance(reply, dict) and "addSheet" in reply:
                    p = reply["addSheet"]["properties"]
                    existing[str(p["title"])] = int(p["sheetId"])
        return existing

    def read_tab(self, tab_name: str) -> list[list[str]]:
        enc = parse.quote(f"'{tab_name}'!A:Z", safe="!:")
        res = self._api_call("GET", f"/values/{enc}")
        return [[str(c) for c in row] for row in (res.get("values") or [])]

    def _format_header(self, sheet_id: int) -> None:
        self._api_call("POST", ":batchUpdate", {
            "requests": [
                {
                    "updateSheetProperties": {
                        "properties": {"sheetId": sheet_id, "gridProperties": {"frozenRowCount": 1}},
                        "fields": "gridProperties.frozenRowCount",
                    }
                },
                {
                    "repeatCell": {
                        "range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1},
                        "cell": {
                            "userEnteredFormat": {
                                "backgroundColor": {"red": 0.92, "green": 0.95, "blue": 0.99},
                                "textFormat": {"bold": True},
                            }
                        },
                        "fields": "userEnteredFormat(backgroundColor,textFormat)",
                    }
                },
            ]
        })

    def upsert_tab_rows(
        self,
        tab_name: str,
        headers: list[str],
        new_rows: list[list[Any]],
        key_col_idx: int = 1,
        sort_key: Any | None = None,
    ) -> dict[str, Any]:
        """Merge new_rows into tab_name by normalized key_col_idx, preserving historical rows."""
        tab_ids = self.ensure_tabs([tab_name])
        existing_values = self.read_tab(tab_name)

        merged: dict[str, list[str]] = {}
        width = len(headers)
        schema_matches = bool(existing_values and existing_values[0][:width] == headers)
        if schema_matches and len(existing_values) > 1:
            for row in existing_values[1:]:
                padded = (row + [""] * width)[:width]
                key = padded[key_col_idx].strip().lower()
                if key:
                    merged[key] = padded

        added = 0
        updated = 0
        for raw_row in new_rows:
            row = [("" if v is None else str(v)) for v in raw_row]
            padded = (row + [""] * width)[:width]
            key = padded[key_col_idx].strip().lower()
            if not key:
                continue
            if key in merged:
                # Preserve non-empty historical values if new row leaves a cell blank
                prev = merged[key]
                merged[key] = [padded[i] if padded[i] != "" else prev[i] for i in range(width)]
                updated += 1
            else:
                merged[key] = padded
                added += 1

        body_rows = list(merged.values())
        if sort_key is not None:
            body_rows.sort(key=sort_key)

        all_rows = [headers] + body_rows
        enc_clear = parse.quote(f"'{tab_name}'!A:Z", safe="!:")
        self._api_call("POST", f"/values/{enc_clear}:clear", {})
        enc_put = parse.quote(f"'{tab_name}'!A1", safe="!:")
        self._api_call(
            "PUT",
            f"/values/{enc_put}?valueInputOption=USER_ENTERED",
            {"range": f"'{tab_name}'!A1", "majorDimension": "ROWS", "values": all_rows},
        )
        if tab_name in tab_ids:
            self._format_header(tab_ids[tab_name])

        return {
            "tab": tab_name,
            "sheet_id": self.sheet_id,
            "added": added,
            "updated": updated,
            "total_rows": len(body_rows),
        }

    def sync_discovery_signals(
        self,
        signals: list[Any],
        tab_name: str = DISCOVERY_TAB,
    ) -> dict[str, Any]:
        """Upsert RawSignal objects or signal dicts into the 找词雷达池 tab."""
        today = datetime.now(UTC).date().isoformat()
        rows: list[list[Any]] = []
        for s in signals:
            if isinstance(s, dict):
                kw = str(s.get("keyword") or "").strip()
                st = str(s.get("site_type") or s.get("site_type_hint") or "")
                src = str(s.get("source") or "")
                url = str(s.get("source_url") or "")
                disc = str(s.get("discovered_at") or today)[:10]
                meta = s.get("raw_meta") if isinstance(s.get("raw_meta"), dict) else s
            else:
                kw = str(getattr(s, "keyword", "") or "").strip()
                st = str(getattr(s, "site_type_hint", "") or "")
                src = str(getattr(s, "source", "") or "")
                url = str(getattr(s, "source_url", "") or "")
                disc = str(getattr(s, "discovered_at", "") or today)[:10]
                meta = getattr(s, "raw_meta", {}) or {}
            if not kw:
                continue
            dom = str(meta.get("domain") or "")
            reg = str(meta.get("registered") or "")
            avg_v = meta.get("avg_monthly_searches")
            lat_v = meta.get("latest_month_searches")
            lo_b = meta.get("low_top_of_page_bid_usd")
            hi_b = meta.get("high_top_of_page_bid_usd")
            bid_str = f"${lo_b}~${hi_b}" if (lo_b is not None and hi_b is not None) else ""
            status = str(meta.get("status") or meta.get("notes") or "")
            if not status and meta.get("player_count"):
                status = f"在线 {meta['player_count']}"
            elif not status and meta.get("hit_pages"):
                status = f"留链 {meta['hit_pages']} 页"
            zh_name, desc_zh = explain_discovery_keyword(kw, site_type=st, source=src, meta=meta)
            src_label = _SOURCE_LABELS.get(src, src)
            st_label = _SITE_TYPE_LABELS.get(st, st)
            rows.append([
                disc or today, kw, zh_name, desc_zh, st_label, src_label, dom, reg,
                "" if avg_v is None else avg_v,
                "" if lat_v is None else lat_v,
                bid_str, url, status,
            ])
        return self.upsert_tab_rows(
            tab_name,
            DISCOVERY_HEADERS,
            rows,
            key_col_idx=1,
            sort_key=lambda r: (r[0], -(int(r[9]) if str(r[9]).isdigit() else 0), r[1].lower()),
        )

    def sync_audit_reports(
        self,
        reports: list[Any],
        tab_name: str = AUDIT_TAB,
    ) -> dict[str, Any]:
        """Upsert AuditReport objects or audit dicts into the 关键词审核结果 tab."""
        today = datetime.now(UTC).date().isoformat()
        rows: list[list[Any]] = []
        for r in reports:
            d = r.to_dict() if hasattr(r, "to_dict") else dict(r)
            kw = str(d.get("keyword") or "").strip()
            if not kw:
                continue
            dims = {int(x["id"]): x for x in (d.get("dimensions") or []) if isinstance(x, dict) and "id" in x}
            vol_ev = ""
            d1 = (dims.get(1) or {}).get("evidence", "")
            d2 = (dims.get(2) or {}).get("evidence", "")
            if d1 or d2:
                vol_ev = f"{d1} / {d2}".strip(" /")
            bid_ev = str((dims.get(23) or {}).get("evidence", ""))
            ru = d.get("risk_and_unverified") or {}
            ec = d.get("execution_checklist") or {}
            mf = d.get("mandatory_fields") or {}
            snap_date = str(ru.get("snapshot_date") or today)[:10]
            route_label = "新词" if d.get("route") == "new_term_route" else "老词"
            verdict_label = _VERDICT_LABELS.get(str(d.get("verdict") or ""), str(d.get("verdict") or ""))
            score_str = "" if d.get("weighted_score") is None else f"{float(d['weighted_score']):.2f}"
            vetoes = d.get("vetoes") or []
            veto_str = "; ".join(
                (v.get("code", "") if isinstance(v, dict) else str(v)) for v in vetoes
            )
            unverified = ru.get("unverified_dimensions") or []
            unverified_str = "；".join(str(x) for x in unverified[:4])
            rows.append([
                snap_date,
                kw,
                route_label,
                verdict_label,
                score_str,
                veto_str,
                vol_ev,
                bid_ev,
                str(mf.get("dim12_weakest_competitor") or ""),
                str(mf.get("dim14_contestable_slots") or ""),
                str(d.get("pricing_status") or ""),
                str(d.get("rd_budget_natural") or ""),
                str(d.get("rd_budget_directory") or ""),
                str(ec.get("target_beat_slot") or ""),
                unverified_str,
            ])

        def _audit_sort(row: list[str]) -> tuple[int, float, str]:
            v_rank = _VERDICT_ORDER.get(row[3], 9)
            try:
                sc = -float(row[4]) if row[4] else 1.0
            except ValueError:
                sc = 1.0
            return (v_rank, sc, row[1].lower())

        return self.upsert_tab_rows(
            tab_name,
            AUDIT_HEADERS,
            rows,
            key_col_idx=1,
            sort_key=_audit_sort,
        )
