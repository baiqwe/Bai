#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, csv
from pathlib import Path
from collections import Counter, defaultdict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

BASE = Path("/opt/data/easystarter_trends")
seen = json.loads((BASE / "state/seen.json").read_text())
tr = json.loads((BASE / "state/translations.json").read_text())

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
        if sc > bs: best, bs = name, sc
    return best

rows = []
for k, v in seen.items():
    q = v.get("query", k)
    rows.append({
        "query": q,
        "zh": tr.get(k, ""),
        "root": v.get("rootKeyword") or "",
        "dir": classify(q, v.get("rootKeyword")),
        "cat": v.get("category") or "",
        "sub": v.get("subcategory") or "",
        "sig": "飙升" if v.get("queryType") == "rising" else "热门",
        "val": v.get("maxValue") or 0,
        "trs": "+".join({"past_7_days":"7天","past_30_days":"30天","past_90_days":"90天","past_12_months":"12个月"}.get(t,t) for t in v.get("timeRanges", [])),
        "first": v.get("first_seen",""),
    })
rows.sort(key=lambda x: -x["val"])

# CSV
csvp = BASE / "output/easystarter_all_words.csv"
with open(csvp, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["关键词(EN)","中文翻译","词根","方向","分类","子分类","信号","热度值","时间范围","首次发现"])
    for r in rows:
        w.writerow([r["query"],r["zh"],r["root"],r["dir"],r["cat"],r["sub"],r["sig"],r["val"],r["trs"],r["first"]])

# Excel
wb = Workbook()
hf = PatternFill("solid", fgColor="1F4E79"); hfont = Font(color="FFFFFF", bold=True)
COLS = ["关键词(EN)","中文翻译","词根","方向","分类","信号","热度值","时间范围","首次发现","子分类"]
def sheet(ws, data, fill=hf):
    ws.append(COLS)
    for r in data:
        ws.append([r["query"],r["zh"],r["root"],r["dir"],r["cat"],r["sig"],r["val"],r["trs"],r["first"],r["sub"]])
    for c in range(1,len(COLS)+1):
        cell=ws.cell(1,c); cell.fill=fill; cell.font=hfont; cell.alignment=Alignment(horizontal="center")
    ws.freeze_panes="A2"
    for i,wid in enumerate([36,26,20,15,13,7,12,15,12,20],1):
        ws.column_dimensions[chr(64+i)].width=wid

ws = wb.active; ws.title = f"全部{len(rows)}"
sheet(ws, rows)
rising30 = [r for r in rows if "30天" in r["trs"] and r["sig"]=="飙升"]
sheet(wb.create_sheet("近30天飙升"), sorted(rising30, key=lambda x:-x["val"]), PatternFill("solid", fgColor="C00000"))
for name in KW:
    sheet(wb.create_sheet(name[:31]), sorted([r for r in rows if r["dir"]==name], key=lambda x:-x["val"]))
sheet(wb.create_sheet("其他"), sorted([r for r in rows if r["dir"]=="其他综合"], key=lambda x:-x["val"]))

xlsx = BASE / "output/easystarter_all_words.xlsx"
wb.save(xlsx)

# 复制到投递目录
import shutil
shutil.copy(xlsx, "/opt/data/cache/documents/EasyStarter_热词全量_最新.xlsx")
shutil.copy(csvp, "/opt/data/cache/documents/EasyStarter_热词全量_最新.csv")

dc = Counter(r["dir"] for r in rows)
print("总词数:", len(rows))
print("近30天飙升:", len(rising30))
print("方向:", dict(dc))
print("Excel:", xlsx)
print("\nTop 20:")
for i, r in enumerate(rows[:20], 1):
    print(f"{i:3d}. {r['query'][:42]:42s} | {r['zh'][:14]:14s} | {r['dir'][:8]:8s} | {r['val']:,}")
