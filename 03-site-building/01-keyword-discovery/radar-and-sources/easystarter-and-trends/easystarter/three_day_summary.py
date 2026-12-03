#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""近三天新词汇总分析"""
import json, re
from pathlib import Path
from collections import Counter, defaultdict

BASE = Path("/opt/data/easystarter_trends")
seen = json.loads((BASE / "state/seen.json").read_text())
tr = json.loads((BASE / "state/translations.json").read_text())

DAYS = {"2026-11-20", "2026-11-21", "2026-11-22"}

# 工具意图词（可建站）
TOOL = ["generator","calculator","converter","maker","creator","editor","tracker","detector",
        "downloader","checker","optimizer","summariz","paraphras","rewrit","translat","planner",
        "template","remover","upscal","resiz","compress","extractor","validator","analyzer",
        "formatter","counter","timer","sorter","merger","splitter","scanner","finder"]

# 噪声：品牌/游戏/人名/影视/体育/新闻
NOISE_PAT = re.compile(
    r"\b(gta|roblox|fortnite|minecraft|nfl|nba|mlb|fifa|ufc|marathon|episode|season|"
    r"trailer|movie|series|cast|actor|actress|netflix|hulu|disney|hbo|spotify|"
    r"promo code|coupon|discount|score|game|stream|twitch|kick|weather|hurricane|"
    r"election|trump|biden|congress|senate|stock|ticker|earnings|price|sale|"
    r"vs |review|wiki|news|death|dies|arrest|police|shooting|"
    r"glp|tirzepatide|semaglutide|ozempic|wegovy)\b", re.I)

BRAND_ONLY = re.compile(r"^[A-Za-z0-9.\-]+$")

def has_tool(q):
    ql = q.lower()
    return any(t in ql for t in TOOL)

rows = []
for k, v in seen.items():
    if v.get("first_seen") not in DAYS:
        continue
    q = v.get("query", k)
    val = v.get("maxValue") or 0
    rows.append({
        "q": q, "zh": tr.get(k, ""), "root": v.get("rootKeyword") or "",
        "val": val, "sig": v.get("queryType"),
        "cat": v.get("category") or "",
        "rising": "past_30_days" in (v.get("timeRanges") or []) and v.get("queryType") == "rising",
        "tool": has_tool(q),
        "noise": bool(NOISE_PAT.search(q)),
        "brandish": bool(BRAND_ONLY.match(q)) and q.islower() is False,
    })

print("近三天新增总数:", len(rows))
print("其中飙升:", sum(1 for r in rows if r["rising"]))
print("含工具意图:", sum(1 for r in rows if r["tool"]))
print("疑似噪声:", sum(1 for r in rows if r["noise"]))

# 可用候选：有工具意图 + 非噪声
cands = [r for r in rows if r["tool"] and not r["noise"]]
print("可建站候选:", len(cands))

# 方向归类
KW = {
 "生图图像": ["image","photo","picture","art","avatar","logo","background","upscal","resiz","uncrop","expand","crop","enhance","face","sticker","meme","wallpaper","thumbnail","poster","portrait","drawing","sketch","render","png","jpg","webp","svg","gif","inpaint","colorize","restore","headshot","icon","collage","mockup","watermark","img","illustration","font"],
 "视频动画": ["video","movie","clip","reel","shorts","youtube","tiktok","subtitle","caption","film","animation","animate","vlog","storyboard","mp4","transcod","frame","lip sync"],
 "声音语音": ["audio","voice","speech","tts","text to speech","music","song","sound","podcast","transcrib","whisper","vocal","mp3","wav","noise","beat","melody","karaoke","lyric","dubbing","sing"],
 "文字文本": ["text","write","writer","essay","article","blog","summar","paraphras","rewrit","translat","grammar","humaniz","prompt","chat","content","email","letter","resume","citation","apa","mla","plagiar","detect","note","transcript","docx","outline","detector"],
 "小工具": ["calculator","calc","convert","converter","generator","checker","compress","format","timer","countdown","qr","password","random","unit","bmi","roi","invoice","payslip","tax","merge","split","json","regex","color","hash","base64","tracker","planner","schedule","calendar","template","validator","parser","extractor","counter","speed","download"],
}
def cls(q, root):
    s = (q + " " + (root or "")).lower()
    best, bs = "其他", 0
    for n, kws in KW.items():
        sc = sum(2 for k in kws if k in s)
        if sc > bs: best, bs = n, sc
    return best

byd = defaultdict(list)
for r in cands:
    r["dir"] = cls(r["q"], r["root"])
    byd[r["dir"]].append(r)
for d in byd: byd[d].sort(key=lambda x: -x["val"])

out = []
out.append("# 📅 近三天新词汇总（2026-11-20 ~ 11-22）\n")
out.append(f"> 来源：EasyStarter 增量数据集（首次发现落在三日内）")
out.append(f"> 新增 **{len(rows):,}** 词 ｜ 飙升 {sum(1 for r in rows if r['rising']):,} ｜ "
           f"含工具意图 **{len(cands):,}** ｜ 已过滤品牌/游戏/新闻噪声\n")
out.append("---\n")

out.append("## 一、可建站候选（按方向）\n")
order = ["生图图像","视频动画","声音语音","文字文本","小工具","其他"]
for d in order:
    lst = byd.get(d, [])
    if not lst: continue
    out.append(f"### {d}（{len(lst)} 词）\n")
    out.append("| 英文关键词 | 中文 | 词根 | 热度 |")
    out.append("|:---|:---|:---|--:|")
    for r in lst[:15]:
        out.append(f"| `{r['q']}` | {r['zh'][:22]} | {r['root'][:18]} | {r['val']:,} |")
    out.append("")

out.append("---\n")
out.append("## 二、纯品牌/新名词（早期信号，非建站词）\n")
brands = sorted([r for r in rows if r["brandish"] and not r["noise"] and not r["tool"]],
                key=lambda x: -x["val"])[:25]
if brands:
    out.append("| 词 | 中文 | 热度 |")
    out.append("|:---|:---|--:|")
    for r in brands:
        out.append(f"| `{r['q']}` | {r['zh'][:24]} | {r['val']:,} |")
else:
    out.append("_无_")
out.append("")

out.append("---\n")
out.append("## 三、噪声占比（说明数据质量）\n")
out.append(f"- 品牌/游戏/新闻类：{sum(1 for r in rows if r['noise']):,} 条（占 {sum(1 for r in rows if r['noise'])*100/len(rows):.0f}%）")
out.append(f"- 有工具意图：{len(cands):,} 条（占 {len(cands)*100/len(rows):.0f}%）")
out.append(f"- 其余长尾：{len(rows)-len(cands)-sum(1 for r in rows if r['noise']):,} 条")

txt = "\n".join(out)
Path("/opt/data/easystarter_trends/reports/三天新词汇总.md").write_text(txt, encoding="utf-8")
print("\n" + txt[:2000])
