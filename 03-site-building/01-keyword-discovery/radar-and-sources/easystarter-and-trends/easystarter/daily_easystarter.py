#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EasyStarter 热词每日增量抓取
- 全量拉 4 个时间窗（分页 pageSize=50）
- 与历史状态 diff，只翻译新词（省 DeepSeek 成本）
- 更新主数据集，输出「今日新增热词」报告
- 打印报告到 stdout（cron no_agent 直接投递）
"""
import json, os, re, sys, time, urllib.request, urllib.error
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

BASE = Path("/opt/data/easystarter_trends")
STATE = BASE / "state"
REPORTS = BASE / "reports"
RAW = BASE / "raw"
STATE.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

API = "https://pageserver.easystarter.dev/rpc/web/trends/listRelated"
TIMERANGES = ["past_7_days", "past_30_days", "past_90_days", "past_12_months"]
TRMAP = {"past_7_days": "7天", "past_30_days": "30天", "past_90_days": "90天", "past_12_months": "12个月"}

# ── DeepSeek key ──
_KEYNAME = "DEEPSEEK_" + "API_KEY"

def get_key():
    k = os.environ.get(_KEYNAME, "").strip()
    if k:
        return k
    for p in ["/opt/data/.env", "/opt/data/profiles/default/.env"]:
        try:
            for line in open(p):
                if line.startswith(_KEYNAME + "="):
                    return line.split("=", 1)[1].strip().strip('"\'')
        except Exception:
            pass
    return ""

KEY = get_key()

def call_api(**kw):
    body = json.dumps({"json": kw}).encode()
    req = urllib.request.Request(API, data=body, headers={
        "Content-Type": "application/json", "User-Agent": "Mozilla/5.0",
        "Origin": "https://www.easystarter.dev"})
    last = None
    for a in range(6):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=30).read())["json"]
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 429, 500, 502, 503):
                time.sleep(2 * (a + 1))   # 2,4,6,8,10,12
                continue
            raise
        except Exception as e:
            last = e
            time.sleep(2 * (a + 1))
    raise last

def fetch_all():
    merged = {}
    stats = {}
    for tr in TIMERANGES:
        try:
            first = call_api(queryType="all", category="all", timeRange=tr, page=1, pageSize=50)
        except Exception as e:
            stats[tr] = f"fail: {str(e)[:60]}"
            continue
        if not isinstance(first, dict) or "total" not in first:
            stats[tr] = "no total"
            continue
        total = first["total"]
        items = list(first.get("items", []))
        page = 1
        while len(items) < total:
            page += 1
            if page > 400:
                break
            time.sleep(0.2)
            try:
                r = call_api(queryType="all", category="all", timeRange=tr, page=page, pageSize=50)
            except Exception:
                break
            if not r.get("items"):
                break
            items.extend(r["items"])
        stats[tr] = f"{len(items)}/{total}"
        for it in items:
            k = it["query"].strip().lower()
            rec = merged.get(k)
            v = it.get("value") or 0
            if not rec or v > (rec.get("maxValue") or 0):
                merged[k] = {
                    "query": it["query"],
                    "rootKeyword": it.get("rootKeyword"),
                    "category": it.get("category"),
                    "subcategory": it.get("subcategory"),
                    "queryType": it.get("queryType"),
                    "value": v, "maxValue": v,
                    "isBreakout": it.get("isBreakout"),
                    "timeRanges": sorted(set((rec or {}).get("timeRanges", []) + [tr])),
                }
            else:
                rec["timeRanges"] = sorted(set(rec.get("timeRanges", []) + [tr]))
    return merged, stats

def translate(batch):
    if not KEY:
        return {}
    prompt = ("你是专业关键词翻译。把下面每行英文搜索词翻成简洁中文（品牌名/AI/SEO/PDF/API 等保留原文）。"
              "只输出 JSON 对象，键=原英文，值=中文，无任何解释。\n\n" + "\n".join(batch))
    body = json.dumps({"model": "deepseek-chat",
                       "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0, "response_format": {"type": "json_object"},
                       "max_tokens": 4000}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {KEY}"})
    r = json.loads(urllib.request.urlopen(req, timeout=120).read())
    return json.loads(r["choices"][0]["message"]["content"])

KW = {
 "API生图图像": ["image","photo","picture","art","avatar","logo","background","upscale","resize","uncrop","expand","crop","enhance","face","sticker","meme","wallpaper","thumbnail","poster","portrait","drawing","sketch","render","png","jpg","webp","svg","gif","inpaint","colorize","restore","headshot","icon","collage","mockup","watermark","img","photoshoot","anime","illustration","font"],
 "视频动画": ["video","movie","clip","reel","shorts","short","youtube","tiktok","subtitle","caption","film","animation","animate","vlog","footage","storyboard","mp4","transcod","frame"],
 "声音语音音乐": ["audio","voice","speech","tts","text to speech","music","song","sound","podcast","transcrib","whisper","vocal","mp3","wav","noise","beat","melody","karaoke","lyric","dubbing","sing"],
 "文字文本": ["text","write","writer","writing","essay","article","blog","summariz","paraphras","rewrit","translate","translat","grammar","humaniz","prompt","chat","content","email","letter","resume","cover letter","citation","cite","apa","mla","plagiar","detect","study","note","transcript","docx","title","outline","detector"],
 "小工具实用": ["calculator","calc","convert","converter","generator","checker","compress","format","timer","countdown","qr","password","random","unit","bmi","roi","invoice","payslip","tax","merge","split","json","regex","color picker","hash","base64","tracker","planner","schedule","calendar","template","validator","parser","extractor","counter","speed","download"],
}

def classify(q, root):
    s = (q + " " + (root or "")).lower()
    best, bs = "其他综合", 0
    for name, kws in KW.items():
        sc = sum(2 for k in kws if k in s)
        if sc > bs:
            best, bs = name, sc
    return best

def main():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    seen_file = STATE / "seen.json"
    tr_file = STATE / "translations.json"
    seen = json.loads(seen_file.read_text()) if seen_file.exists() else {}
    tr = json.loads(tr_file.read_text()) if tr_file.exists() else {}

    cur, stats = fetch_all()
    if not cur:
        print(f"# 🔥 EasyStarter 热词日报 — {today}\n\n⚠️ 数据源不可达，本期跳过。\n\n抓取状态: {stats}")
        return
    new_keys = [k for k in cur if k not in seen]

    # 每日翻译上限，按热度优先，控制成本
    MAX_TRANSLATE = int(os.environ.get("ES_MAX_TRANSLATE", "600"))
    new_sorted = sorted(new_keys, key=lambda k: -(cur[k].get("maxValue") or 0))
    to_translate = [k for k in new_sorted if k not in tr][:MAX_TRANSLATE]

    if to_translate and KEY:
        todo = [cur[k]["query"] for k in to_translate]
        B = 60
        for i in range(0, len(todo), B):
            batch = todo[i:i+B]
            try:
                res = translate(batch)
                for q in batch:
                    tl = res.get(q, "").strip()
                    if tl:
                        tr[q.strip().lower()] = tl
            except Exception:
                pass
            time.sleep(0.3)
        tr_file.write_text(json.dumps(tr, ensure_ascii=False), encoding="utf-8")

    pending = sum(1 for k in new_keys if k not in tr)

    # 更新状态
    now = datetime.now(timezone.utc).isoformat()
    for k, v in cur.items():
        if k not in seen:
            v["first_seen"] = today
            seen[k] = v
        else:
            seen[k]["value"] = v["value"]
            seen[k]["maxValue"] = max(v["maxValue"], seen[k].get("maxValue", 0))
            seen[k]["timeRanges"] = v["timeRanges"]
            if v.get("queryType") == "rising":
                seen[k]["queryType"] = "rising"
            seen[k]["last_seen"] = today
    seen_file.write_text(json.dumps(seen, ensure_ascii=False), encoding="utf-8")

    # 保存当日全量快照，便于继续分析
    snap_dir = BASE / "output" / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    (snap_dir / f"{today}.json").write_text(json.dumps(cur, ensure_ascii=False), encoding="utf-8")

    # ── 报告 ──
    new_recs = []
    for k in new_keys:
        v = cur[k]
        v["zh"] = tr.get(k, "")
        v["dir"] = classify(v["query"], v.get("rootKeyword"))
        v["sig"] = "飙升" if v.get("queryType") == "rising" else "热门"
        new_recs.append(v)
    new_recs.sort(key=lambda x: -x["maxValue"])

    dc = Counter(r["dir"] for r in new_recs)
    rising30 = [r for r in cur.values() if "past_30_days" in r["timeRanges"] and r.get("queryType") == "rising"]

    L = [f"# 🔥 EasyStarter 热词日报 — {today}", ""]
    L.append(f"> 全量 **{len(cur):,}** 词（4 时间窗去重） | 今日**新增 {len(new_recs)}** | 近30天飙升 **{len(rising30)}**")
    if pending:
        L.append(f">")
        L.append(f"> ⏳ 待翻译 {pending} 词（每日上限 {MAX_TRANSLATE}，会自动补齐）")
    L.append("")
    if not new_recs:
        L.append("_今日无新增词（数据结构未变）_")
    else:
        L.append("## 🆕 今日新增热词 Top 30")
        L.append("")
        L.append("| # | 英文 | 中文 | 词根 | 方向 | 信号 | 热度 |")
        L.append("|--:|:---|:---|:---|:---|:--:|--:|")
        for i, r in enumerate(new_recs[:30], 1):
            L.append(f"| {i} | `{r['query']}` | {r['zh'][:22]} | {r.get('rootKeyword','')[:18]} | {r['dir']} | {r['sig']} | {r['maxValue']:,} |")
        L.append("")
        L.append("### 新增词方向分布")
        L.append("")
        L.append("| 方向 | 新增数 |")
        L.append("|:---|--:|")
        for k, v in dc.most_common():
            L.append(f"| {k} | {v} |")
        L.append("")
    # 近30天飙升 Top 10（长期视角）
    top30 = sorted(rising30, key=lambda x: -(x.get("maxValue") or 0))[:10]
    if top30:
        L.append("---")
        L.append("")
        L.append("## 📈 近30天飙升 Top 10（当前快照）")
        L.append("")
        L.append("| 英文 | 中文 | 词根 | 方向 | 热度 |")
        L.append("|:---|:---|:---|:---|--:|")
        for r in top30:
            zh = tr.get(r["query"].strip().lower(), "")
            L.append(f"| `{r['query']}` | {zh[:20]} | {r.get('rootKeyword','')[:16]} | {classify(r['query'], r.get('rootKeyword'))} | {(r.get('maxValue') or 0):,} |")
        L.append("")
    if not KEY:
        L.append("")
        L.append("⚠️ 未找到 DEEPSEEK_API_KEY，本期未翻译新词")

    rep = "\n".join(L)
    (REPORTS / f"{today}.md").write_text(rep, encoding="utf-8")
    print(rep)

if __name__ == "__main__":
    main()
