#!/usr/bin/env python3
"""
New-Term Monitoring Radar V2 (新词监控雷达 V2)
Combines:
  - Channel A: Day-0 AI Model / Product Leaks (TestingCatalog RSS, fal.ai catalog, OpenRouter new models)
  - Channel B: Viral Social Video & Effect Trends (MakeViral.ai templates & views, KnowYourMeme Trending)
  - Channel C: Active Blog-Comment Backlink Pool (108 active pages, last 3d new surge domains)
  - Decision Engine (inspired by zhuyansen/new-term-radar):
      * Name + grounded generic search term on the same table
      * Brand warning flag (⚠)
      * Modality priority (🎬 > 🎙 > 🖼 > 🎮 > 🛠 > 📝) + Manual-workflow gap flag (⚡)
      * Free fast EMD domain squat check (DNS + direct TLD RDAP across 6 TLDs)
      * Day-1 & Day-3 re-read tracking in data/new_term_radar_v2/state.json
      * Tiered decision: 优先 / 观察 ↓ / 观察 / 跳过
  - Outputs:
      * reports/new_term_radar_v2/radar_v2_<YYYY-MM-DD>.md & .csv
      * Google Sheet `AI协作` -> tab `新词雷达-决策表`
"""

import argparse
import asyncio
import csv
import datetime as dt
import json
import os
import re
import socket
import sys
import time
from collections import Counter, defaultdict
from urllib.parse import urlparse

from scrapling.fetchers import AsyncFetcher

BOT_HOME = "/opt/data/home/.orca/bots/bot"
STATE_DIR = os.path.join(BOT_HOME, "data", "new_term_radar_v2")
STATE_PATH = os.path.join(STATE_DIR, "state.json")
ACTIVE_BLOGS_PATH = os.path.join(BOT_HOME, "data", "active_blog_comment_urls.json")
REPORT_DIR = os.path.join(BOT_HOME, "reports", "new_term_radar_v2")
SHEET_TAB = "新词雷达-决策表"

os.makedirs(STATE_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

sys.path.insert(0, os.path.join(BOT_HOME, "scripts"))
import sync_google_sheet as sgs

BRAND_KEYWORDS = {
    "google", "gemini", "openai", "chatgpt", "gpt", "claude", "anthropic",
    "grok", "xai", "meta", "llama", "alibaba", "qwen", "wan", "bytedance",
    "seedance", "seedream", "tiktok", "capcut", "instagram", "youtube",
    "roblox", "minecraft", "pokemon", "gta", "disney", "marvel", "x-men",
    "baki", "duolingo", "netflix", "spotify", "adobe", "figma", "apple",
    "microsoft", "nvidia", "amazon", "aws", "notebooklm", "midjourney",
    "sora", "veo", "kling", "runway", "elevenlabs", "suno", "udio",
    "minimax", "hunyuan", "ideogram", "deepseek", "perplexity", "cursor",
}

MANUAL_GAP_HINTS = (
    "manual", "keyframe", "capcut", "alight motion", "photoshop", "blender",
    "workflow", "step-by-step", "prompt", "how to make", "diy", "no app",
    "edit by hand", "template", "tutorial", "hack",
)

TLD_RDAP = {
    "com": "https://rdap.verisign.com/com/v1/domain/",
    "ai": "https://rdap.identitydigital.services/rdap/domain/",
    "app": "https://pubapi.registry.google/rdap/domain/",
    "video": "https://rdap.identitydigital.services/rdap/domain/",
    "org": "https://rdap.publicinterestregistry.org/rdap/domain/",
    "me": "https://rdap.identitydigital.services/rdap/domain/",
}
EMD_TLDS = ["com", "ai", "app", "video", "org", "me"]


def clean_slug(term: str) -> str:
    t = re.sub(r"\b(trend|edit|template|generator|maker)\b", "", term, flags=re.I)
    s = re.sub(r"[^a-z0-9]+", "", t.lower())
    return s[:28] if len(s) >= 3 else re.sub(r"[^a-z0-9]+", "", term.lower())[:28]


def has_brand_risk(text: str) -> bool:
    low = text.lower()
    for b in BRAND_KEYWORDS:
        if re.search(rf"\b{re.escape(b)}\b", low):
            return True
    return False


def detect_modality(text: str, channel: str = ""):
    low = text.lower()
    if any(k in low for k in ("video", "dance", "clip", "reel", "tiktok", "animation", "headbop", "movie", "motion", "3d", "wan", "veo", "seedance", "happywan", "black falcon")):
        return "🎬 视频", 5
    if any(k in low for k in ("audio", "voice", "tts", "speech", "music", "song", "sound", "dub", "podcast")):
        return "🎙 语音/音频", 4
    if any(k in low for k in ("image", "photo", "banana", "seedream", "flux", "ideogram", "svg", "portrait", "avatar", "face", "photobooth", "poster", "thumbnail", "sticker", "layer")):
        return "🖼 图像", 3
    if channel.startswith("B-病毒特效"):
        return "🎬 视频", 5
    if any(k in low for k in ("game", "quiz", "puzzle", "wordle", "trivia", "simulator", "wiki", "meme", "test", "psl")):
        return "🎮 游戏/测试", 2
    if any(k in low for k in ("calculator", "converter", "generator", "parser", "formatter", "timer", "sheet", "pdf", "html", "map", "tool", "sdk", "agent", "api")):
        return "🛠 实用工具", 1
    return "📝 文本/其他", 0


def has_manual_gap(text: str) -> bool:
    low = text.lower()
    return any(h in low for h in MANUAL_GAP_HINTS)


def parse_views_num(text: str) -> int:
    m = re.search(r"(\d+(?:\.\d+)?)\s*([KMB])\b", text, re.I)
    if not m:
        return 0
    val = float(m.group(1))
    unit = m.group(2).upper()
    mult = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[unit]
    return int(val * mult)


def derive_generic_term(name: str, channel: str, modality: str, evidence: str) -> str:
    low = (name + " " + evidence).lower()
    base = re.sub(r"\b(ai|trend|video|generator|maker|model|app|online|free)\b", "", name, flags=re.I)
    base = " ".join(base.split()).strip(" -–—:")
    if channel.startswith("B-"):
        if "photo" in low or "photobooth" in low:
            return f"{base.lower()} ai photo generator" if base else "viral ai photo template"
        if "dance" in low:
            return f"{base.lower()} ai dance video maker" if base else "ai dance video generator"
        return f"{base.lower()} ai video maker" if base else "viral tiktok ai video generator"
    if channel.startswith("A-"):
        if "🎬" in modality:
            return f"{name.lower()} video generator"
        if "🖼" in modality:
            return f"{name.lower()} image editor"
        if "🎙" in modality:
            return f"{name.lower()} voice generator"
        return f"{name.lower()} api / online tool"
    return f"{base.lower()} online tool" if base else name.lower()


# ---------------- Channel B: MakeViral.ai + KnowYourMeme ----------------
async def fetch_channel_b(warns: list) -> list:
    leads = []
    # 1. MakeViral.ai homepage + /templates
    for url in ["https://makeviral.ai/", "https://makeviral.ai/templates"]:
        try:
            p = await AsyncFetcher.get(url, impersonate="chrome", stealthy_headers=True, timeout=15, retries=0)
            if getattr(p, "status", 0) != 200:
                warns.append(f"MakeViral {url}: HTTP {getattr(p, 'status', 0)}")
                continue
            seen_hrefs = set()
            # Extract template/tool links with context text
            for a in p.css("a[href*='/templates/'], a[href*='/tools/']"):
                href = (a.attrib.get("href") or "").strip()
                if not href or href in seen_hrefs:
                    continue
                seen_hrefs.add(href)
                full_url = href if href.startswith("http") else "https://makeviral.ai" + href
                txt = " ".join((a.get_all_text(separator=" ") or "").split())
                if not txt or len(txt) < 3:
                    continue
                # Extract clean title (strip trailing 'Trending now' / view counts / credits)
                views = parse_views_num(txt)
                title = re.sub(r"\bTrending now\b", "", txt, flags=re.I)
                title = re.sub(r"\bFrom\s+\d+\s+credits.*", "", title, flags=re.I)
                title = re.sub(r"\b\d+(?:\.\d+)?[KMB]\s+views.*", "", title, flags=re.I)
                title = title.strip(" ·-|")[:50]
                if not title or len(title) < 3:
                    continue
                # Take first 4-5 words if sentence-like
                words = title.split()
                if len(words) > 5:
                    # Keep concise name from slug if title has tagline appended
                    slug_name = href.rstrip("/").split("/")[-1]
                    slug_name = re.sub(r"-(ai-video|video-generator|trend|generator)$", "", slug_name)
                    title = " ".join(w.capitalize() for w in slug_name.split("-") if w)
                leads.append({
                    "name": title,
                    "channel": "B-病毒特效(MakeViral)",
                    "heat_score": min(100, 65 + (25 if views >= 1_000_000 else 15 if views >= 200_000 else 5)),
                    "heat_label": f"MakeViral 热门 ({views/1e6:.1f}M播放)" if views >= 1_000_000 else ("MakeViral 热门趋势" if "trending" in txt.lower() else "MakeViral 模板"),
                    "evidence_text": txt[:140],
                    "evidence_url": full_url,
                })
            # Also parse ranked list on homepage (e.g. "2 Headbop Trend From 44 credits 1.3M views")
            full_text = " ".join((p.get_all_text(separator=" ") or "").split())
            for m in re.finditer(r"\b(\d{1,2})\s+([A-Z][A-Za-z0-9, '\-]{2,32}?)\s+(?:From\s+)?(\d+)\s+credits\s+(\d+(?:\.\d+)?[KMB])\s+views", full_text):
                rank_n, name, creds, vstr = m.groups()
                vnum = parse_views_num(vstr)
                leads.append({
                    "name": name.strip(),
                    "channel": "B-病毒特效(MakeViral)",
                    "heat_score": min(100, 75 + (20 if vnum >= 1_000_000 else 10)),
                    "heat_label": f"MakeViral #{rank_n} ({vstr}播放)",
                    "evidence_text": f"Homepage Top #{rank_n}: {name.strip()} ({creds} credits, {vstr} views on top post)",
                    "evidence_url": "https://makeviral.ai/",
                })
        except Exception as e:
            warns.append(f"MakeViral {url}: {type(e).__name__}: {str(e)[:80]}")

    # 2. KnowYourMeme Trending
    try:
        p = await AsyncFetcher.get("https://knowyourmeme.com/memes/trending", impersonate="chrome", stealthy_headers=True, timeout=14, retries=0)
        if getattr(p, "status", 0) == 200:
            cnt = 0
            for a in p.css("a[href^='/memes/']"):
                href = (a.attrib.get("href") or "").strip()
                if href in ("/memes/trending", "/memes/popular", "/memes/confirmed") or "?" in href:
                    continue
                txt = " ".join((a.get_all_text(separator=" ") or "").split())
                if 3 <= len(txt) <= 45 and not any(x in txt.lower() for x in ("read more", "view all", "memes")):
                    leads.append({
                        "name": txt,
                        "channel": "B-病毒热梗(KnowYourMeme)",
                        "heat_score": 65,
                        "heat_label": "KnowYourMeme Trending",
                        "evidence_text": f"KYM Trending meme: {txt}",
                        "evidence_url": "https://knowyourmeme.com" + href,
                    })
                    cnt += 1
                    if cnt >= 10:
                        break
        else:
            warns.append(f"KnowYourMeme Trending: HTTP {getattr(p, 'status', 0)}")
    except Exception as e:
        warns.append(f"KnowYourMeme Trending: {type(e).__name__}: {str(e)[:80]}")

    return leads


# ---------------- Channel A: TestingCatalog RSS + fal.ai + OpenRouter ----------------
async def fetch_channel_a(warns: list, now_utc: dt.datetime) -> list:
    leads = []
    cutoff = now_utc - dt.timedelta(days=5)

    # 1. TestingCatalog RSS
    try:
        r = await AsyncFetcher.get("https://www.testingcatalog.com/rss/", impersonate="chrome", stealthy_headers=True, timeout=14, retries=0)
        if getattr(r, "status", 0) == 200:
            txt = r.body.decode("utf-8", errors="ignore") if isinstance(r.body, (bytes, bytearray)) else str(r.body)
            for it in re.findall(r"<item>(.*?)</item>", txt, re.S)[:15]:
                tm = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", it, re.S)
                lm = re.search(r"<link>(.*?)</link>", it, re.S)
                dm = re.search(r"<description>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</description>", it, re.S)
                title = (tm.group(1).strip() if tm else "")
                link = (lm.group(1).strip() if lm else "")
                desc = re.sub(r"<[^>]+>", " ", dm.group(1)) if dm else ""
                desc = " ".join(desc.split())[:180]
                if not title:
                    continue
                # Extract capitalized product/model name heuristically
                # e.g., "Google launches Nano Banana 3...", "OpenAI routes ... GPT 6.3 Astra", "Alibaba ... Wan 4.0 ... Black Falcon"
                m_mod = re.search(
                    r"\b(Nano Banana \d+(?:\.\d+)?|Neon Banana|Black Falcon|HappyWan|Wan \d+(?:\.\d+)?|GPT[- ]?\d+(?:\.\d+)?(?:\s+[A-Z][a-z]+)?|Grok \d+(?:\.\d+)?|Claude [A-Z][a-z]+ \d+(?:\.\d+)?|Gemini \d+(?:\.\d+)?(?:\s+[A-Z][a-z]+)?|Seedance \d+(?:\.\d+)?|Seedream \d+(?:\.\d+)?|PixelBots|Inkling \d+(?:\s+Mini)?|Flow Agent|Auto router)\b",
                    title + " " + desc,
                )
                name = m_mod.group(1) if m_mod else title[:45]
                leads.append({
                    "name": name,
                    "channel": "A-Day0情报(TestingCatalog)",
                    "heat_score": 85 if m_mod else 70,
                    "heat_label": "TestingCatalog 首发/拆包",
                    "evidence_text": f"{title} — {desc[:110]}",
                    "evidence_url": link,
                })
        else:
            warns.append(f"TestingCatalog RSS: HTTP {getattr(r, 'status', 0)}")
    except Exception as e:
        warns.append(f"TestingCatalog RSS: {type(e).__name__}: {str(e)[:80]}")

    # 2. fal.ai newest public models (first 3 pages)
    try:
        cursor = None
        for _ in range(3):
            u = "https://api.fal.ai/v1/models" + (f"?cursor={cursor}" if cursor else "")
            r = await AsyncFetcher.get(u, timeout=14, retries=0)
            if getattr(r, "status", 0) != 200:
                warns.append(f"fal.ai catalog: HTTP {getattr(r, 'status', 0)}")
                break
            j = json.loads(r.body.decode("utf-8", errors="ignore"))
            for m in j.get("models", []):
                meta = m.get("metadata") or {}
                dstr = meta.get("date") or meta.get("updated_at") or ""
                if dstr[:10] >= cutoff.strftime("%Y-%m-%d"):
                    dname = (meta.get("display_name") or m.get("endpoint_id") or "").strip()
                    if not dname:
                        continue
                    leads.append({
                        "name": dname[:45],
                        "channel": "A-API目录(fal.ai)",
                        "heat_score": 78,
                        "heat_label": f"fal.ai 上新 ({dstr[:10]})",
                        "evidence_text": f"category={meta.get('category','')}; {(meta.get('description') or '')[:110]}",
                        "evidence_url": meta.get("model_url") or f"https://fal.ai/models/{m.get('endpoint_id','')}",
                    })
            cursor = j.get("next_cursor")
            if not cursor or not j.get("has_more"):
                break
    except Exception as e:
        warns.append(f"fal.ai catalog: {type(e).__name__}: {str(e)[:80]}")

    # 3. OpenRouter recent models
    try:
        r = await AsyncFetcher.get("https://openrouter.ai/api/v1/models", timeout=14, retries=0)
        if getattr(r, "status", 0) == 200:
            j = json.loads(r.body.decode("utf-8", errors="ignore"))
            cutoff_ts = cutoff.timestamp()
            for m in j.get("data", []):
                cr = m.get("created") or 0
                if cr >= cutoff_ts:
                    name = (m.get("name") or m.get("id") or "").strip()
                    if ":" in name:
                        name = name.split(":", 1)[1].strip()
                    leads.append({
                        "name": name[:45],
                        "channel": "A-API目录(OpenRouter)",
                        "heat_score": 76,
                        "heat_label": f"OpenRouter 上新 ({dt.datetime.fromtimestamp(cr, dt.timezone.utc).strftime('%Y-%m-%d')})",
                        "evidence_text": f"id={m.get('id','')}; ctx={m.get('context_length','')}",
                        "evidence_url": f"https://openrouter.ai/{m.get('id','')}",
                    })
    except Exception as e:
        warns.append(f"OpenRouter catalog: {type(e).__name__}: {str(e)[:80]}")

    return leads


# ---------------- Channel C: Active Blog-Comment Pool (last 3d surge) ----------------
async def fetch_channel_c(warns: list, now_utc: dt.datetime, skip_blogs: bool = False) -> list:
    if skip_blogs or not os.path.exists(ACTIVE_BLOGS_PATH):
        return []
    with open(ACTIVE_BLOGS_PATH, encoding="utf-8") as f:
        urls = json.load(f)

    # Lightweight fast scan of top 50 active comment pages (keeps total run under 30s)
    sys.path.insert(0, "/opt/data/home/.gemini/antigravity-cli/brain/0c925491-fbd3-4d7e-a7b2-2ed1bf0915fd/scratch")
    try:
        import crawl_backlinks as cb
        cb.NOW = now_utc
    except Exception as e:
        warns.append(f"Blog-comment crawler import failed: {e}")
        return []

    cutoff_str = (now_utc - dt.timedelta(days=3)).strftime("%Y-%m-%d")
    sem = asyncio.Semaphore(25)
    stats = {"ok": 0, "with_comments": 0, "http_fail": [], "blocked": [], "errors": []}
    rows = [{"url": u, "type": "blog_comment"} for u in urls[:60]]
    batches = await asyncio.gather(*[cb.fetch_one(sem, r, stats) for r in rows])
    recent = [
        x for b in batches for x in b
        if x["section"].startswith("comment") and x["date"] and x["date"] >= cutoff_str
    ]
    by_dom = defaultdict(lambda: {"sources": set(), "anchors": Counter(), "latest": ""})
    for x in recent:
        d = x["target_domain"]
        by_dom[d]["sources"].add(x["source_url"])
        if x["anchor"]:
            a = re.sub(r"\s+says:$", "", x["anchor"].strip(), flags=re.I)
            if a:
                by_dom[d]["anchors"][a] += 1
        if x["date"] > by_dom[d]["latest"]:
            by_dom[d]["latest"] = x["date"]

    leads = []
    for dom, info in sorted(by_dom.items(), key=lambda kv: -len(kv[1]["sources"]))[:15]:
        if len(info["sources"]) < 2:
            continue
        stem = dom.split(".")[0].replace("-", " ").strip()
        top_a = info["anchors"].most_common(1)[0][0] if info["anchors"] else stem
        leads.append({
            "name": stem,
            "channel": "C-外链评论池",
            "heat_score": min(95, 55 + len(info["sources"]) * 6),
            "heat_label": f"近3天外链池命中 {len(info['sources'])} 页",
            "evidence_text": f"域名 {dom} 在 {len(info['sources'])} 个博客评论页留链 (最新 {info['latest']}, 锚文本: {top_a[:40]})",
            "evidence_url": f"https://{dom}/",
        })
    return leads


# ---------------- Fast EMD Squat Check (DNS + Direct TLD RDAP) ----------------
async def check_emd_for_slug(sem_dns, sem_rdap, slug: str, cutoff_7d_str: str) -> dict:
    if not slug or len(slug) < 3:
        return {"com_taken": False, "live_count": 0, "recent_7d": 0, "live_tlds": []}
    loop = asyncio.get_running_loop()

    async def probe_tld(tld):
        dom = f"{slug}.{tld}"
        async with sem_dns:
            try:
                res = await asyncio.wait_for(loop.getaddrinfo(dom, 443, type=socket.SOCK_STREAM), timeout=2.0)
                if not res:
                    return None
            except Exception:
                return None
        # Live in DNS -> check RDAP registration date
        reg = ""
        base = TLD_RDAP.get(tld)
        if base:
            async with sem_rdap:
                try:
                    r = await AsyncFetcher.get(base + dom, timeout=6, retries=0)
                    if getattr(r, "status", 0) == 200:
                        raw = r.body.decode("utf-8", errors="ignore")
                        for ev in json.loads(raw).get("events", []):
                            if ev.get("eventAction") in ("registration", "registered"):
                                m = re.match(r"(\d{4}-\d{2}-\d{2})", ev.get("eventDate", ""))
                                if m:
                                    reg = m.group(1)
                                    break
                except Exception:
                    pass
        return (tld, reg)

    hits = [h for h in await asyncio.gather(*[probe_tld(t) for t in EMD_TLDS]) if h]
    com_taken = any(t == "com" for t, _ in hits)
    recent_7d = sum(1 for _, reg in hits if reg and reg >= cutoff_7d_str)
    return {
        "com_taken": com_taken,
        "live_count": len(hits),
        "recent_7d": recent_7d,
        "live_tlds": [f".{t}({reg[5:]})" if reg else f".{t}" for t, reg in hits],
    }


def load_state() -> dict:
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"terms": {}}


def save_state(state: dict):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def sync_to_sheet(rows_for_sheet: list):
    token = sgs.get_access_token()
    tab_ids = sgs.ensure_tabs(token, [SHEET_TAB])
    sgs.write_tab(token, SHEET_TAB, rows_for_sheet)
    sgs.format_headers(token, [tab_ids[SHEET_TAB]])


async def run_radar(no_sync: bool = False, skip_blogs: bool = False):
    t0 = time.time()
    now_utc = dt.datetime.now(dt.timezone.utc)
    today_str = now_utc.strftime("%Y-%m-%d")
    cutoff_7d_str = (now_utc - dt.timedelta(days=7)).strftime("%Y-%m-%d")

    warns = []
    ch_b, ch_a, ch_c = await asyncio.gather(
        fetch_channel_b(warns),
        fetch_channel_a(warns, now_utc),
        fetch_channel_c(warns, now_utc, skip_blogs=skip_blogs),
    )
    raw_leads = ch_b + ch_a + ch_c

    # Deduplicate by normalized name, merging channels & keeping highest heat
    merged = {}
    for ld in raw_leads:
        norm_name = re.sub(r"\b(ai|trend|video|edit)\b", "", ld["name"].lower())
        key = re.sub(r"[^a-z0-9]+", " ", norm_name).strip() or re.sub(r"[^a-z0-9]+", " ", ld["name"].lower()).strip()
        if not key or len(key) < 3 or key in ("home", "tools", "templates", "trending", "ai", "video", "image"):
            continue
        if key not in merged:
            merged[key] = dict(ld)
            merged[key]["channels"] = {ld["channel"]}
        else:
            merged[key]["channels"].add(ld["channel"])
            if ld["heat_score"] > merged[key]["heat_score"]:
                merged[key]["heat_score"] = ld["heat_score"]
                merged[key]["heat_label"] = ld["heat_label"]
                merged[key]["evidence_text"] = ld["evidence_text"]
                merged[key]["evidence_url"] = ld["evidence_url"]

    # Score & keep top 45 candidates (>= 60 heat score, matching new-term-radar 0.6 cutoff)
    candidates = [v for v in merged.values() if v["heat_score"] >= 60]
    for c in candidates:
        mod_label, mod_rank = detect_modality(c["name"] + " " + c["evidence_text"], c["channel"])
        c["modality"] = mod_label
        c["mod_rank"] = mod_rank
        c["brand_warn"] = has_brand_risk(c["name"])
        c["manual_gap"] = has_manual_gap(c["evidence_text"])
        c["slug"] = clean_slug(c["name"])
        c["generic_term"] = derive_generic_term(c["name"], c["channel"], mod_label, c["evidence_text"])
        c["multi_channel"] = len(c["channels"]) >= 2

    candidates.sort(key=lambda x: (-int(x["multi_channel"]), -x["heat_score"], -x["mod_rank"], x["name"]))
    top_cands = candidates[:40]

    # Run fast EMD check on all top 40 candidates
    sem_dns = asyncio.Semaphore(60)
    sem_rdap = asyncio.Semaphore(15)
    emd_results = await asyncio.gather(*[check_emd_for_slug(sem_dns, sem_rdap, c["slug"], cutoff_7d_str) for c in top_cands])

    state = load_state()
    terms_state = state.setdefault("terms", {})

    final_rows = []
    for c, emd in zip(top_cands, emd_results):
        tkey = c["slug"] or c["name"].lower()
        st = terms_state.get(tkey)
        if not st:
            st = {"first_seen": today_str, "last_seen": today_str, "seen_count": 1, "first_emd": emd["live_count"]}
            age_label = f"🆕 首日({today_str[5:]})"
        else:
            st["last_seen"] = today_str
            st["seen_count"] = st.get("seen_count", 1) + 1
            days_old = (dt.date.fromisoformat(today_str) - dt.date.fromisoformat(st["first_seen"])).days
            if days_old == 3:
                age_label = f"🔁 第3天复读(首见{st['first_seen'][5:]})"
            else:
                age_label = f"持续{days_old}天(首见{st['first_seen'][5:]})"
        terms_state[tkey] = st

        # Decision tier logic (inspired by zhuyansen/new-term-radar)
        if c["heat_score"] >= 80 or c["multi_channel"] or (c["manual_gap"] and c["heat_score"] >= 70):
            if emd["live_count"] >= 4:
                decision = "观察 ↓"
                dec_rank = 2
            else:
                decision = "优先"
                dec_rank = 1
        elif c["heat_score"] >= 65:
            decision = "观察"
            dec_rank = 3
        else:
            decision = "跳过"
            dec_rank = 4

        emd_summary = (
            f"{emd['live_count']}/6已解析 (近7天+{emd['recent_7d']}): {', '.join(emd['live_tlds'][:4])}"
            if emd["live_count"] > 0 else "0/6 未抢注 (蓝海)"
        )
        mod_display = c["modality"] + (" ⚡" if c["manual_gap"] else "")
        type_display = ("⚠ " if c["brand_warn"] else "") + (
            "病毒特效词" if any(ch.startswith("B-") for ch in c["channels"])
            else ("模型/产品新词" if any(ch.startswith("A-") for ch in c["channels"]) else "外链新站词")
        )

        final_rows.append({
            "dec_rank": dec_rank,
            "decision": decision,
            "name": c["name"],
            "generic_term": c["generic_term"],
            "type": type_display,
            "modality": mod_display,
            "mod_rank": c["mod_rank"],
            "channels": " + ".join(sorted(c["channels"])),
            "age": age_label,
            "heat": c["heat_label"],
            "heat_score": c["heat_score"],
            "emd": emd_summary,
            "emd_live": emd["live_count"],
            "evidence_text": c["evidence_text"],
            "evidence_url": c["evidence_url"],
        })

    save_state(state)
    final_rows.sort(key=lambda r: (r["dec_rank"], -r["mod_rank"], -r["heat_score"], r["emd_live"], r["name"]))

    # Save CSV
    csv_path = os.path.join(REPORT_DIR, f"radar_v2_{today_str}.csv")
    csv_fields = ["决策档位", "新词名称", "对应通用需求词", "类型", "模态/缺口", "来自(信源通道)", "新词追踪", "热度信号", "EMD抢注快检(6后缀)", "依据原文", "来源链接"]
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(csv_fields)
        for r in final_rows:
            w.writerow([
                r["decision"], r["name"], r["generic_term"], r["type"], r["modality"],
                r["channels"], r["age"], r["heat"], r["emd"], r["evidence_text"], r["evidence_url"]
            ])

    # Save Markdown report
    md_path = os.path.join(REPORT_DIR, f"radar_v2_{today_str}.md")
    tier_counts = Counter(r["decision"] for r in final_rows)
    md_lines = [
        f"# 新词监控雷达 V2 日报｜{today_str} UTC",
        "",
        f"> 扫描通道：A-Day0情报（{len(ch_a)}条） / B-病毒特效热词（{len(ch_b)}条） / C-外链评论池（{len(ch_c)}条）｜初筛保留 **{len(final_rows)}** 条｜耗时 {time.time()-t0:.1f}s",
        f"> 决策分布：**优先 {tier_counts['优先']}** · **观察 ↓（已拥挤） {tier_counts['观察 ↓']}** · **观察 {tier_counts['观察']}** · **跳过 {tier_counts['跳过']}**",
        "",
        "| 决策 | 新词名称 | 对应通用需求词 | 类型 | 模态/缺口 | 来自 | 新词追踪 | 热度信号 | EMD抢注快检 | 来源 |",
        "| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in final_rows:
        md_lines.append(
            f"| **{r['decision']}** | {r['name']} | `{r['generic_term']}` | {r['type']} | {r['modality']} | {r['channels']} | {r['age']} | {r['heat']} | {r['emd']} | [原文]({r['evidence_url']}) |"
        )
    md_lines += [
        "",
        "### 决策与标记规则",
        "- **`优先`**：高热度/多通道交叉/含手工缺口 `⚡`，且 6 大后缀 EMD 抢注 ≤3 个（蓝海窗口）。",
        "- **`观察 ↓`**：达到优先热度但 6 大后缀已抢注 ≥4 个（已显拥挤，自动降级提醒谨慎）。",
        "- **`⚠`**：含品牌/IP 词（保留但由站长自行评估商标/版权风险）；**`⚡`**：原文提及手工剪辑/Prompt 流程，存在一键网页工具缺口。",
        "- **模态排序权重**：`🎬 视频 > 🎙 语音/音频 > 🖼 图像 > 🎮 游戏/测试 > 🛠 实用工具 > 📝 文本`。",
    ]
    if warns:
        md_lines += ["", "### 本轮采集告警（WARN）"] + [f"- {w}" for w in warns]
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    # Sync to Google Sheet `新词雷达-决策表`
    sheet_synced = False
    if not no_sync:
        try:
            sheet_rows = [["扫描日期", "决策档位", "新词名称", "对应通用需求词", "类型", "模态/缺口", "来自(信源通道)", "新词追踪", "热度信号", "EMD抢注快检(6后缀)", "依据原文", "来源链接"]]
            for r in final_rows:
                sheet_rows.append([
                    today_str, r["decision"], r["name"], r["generic_term"], r["type"], r["modality"],
                    r["channels"], r["age"], r["heat"], r["emd"], r["evidence_text"], r["evidence_url"]
                ])
            sync_to_sheet(sheet_rows)
            sheet_synced = True
        except Exception as e:
            warns.append(f"Google Sheets sync failed: {e}")

    print(f"DONE in {time.time()-t0:.1f}s | A={len(ch_a)} B={len(ch_b)} C={len(ch_c)} | kept={len(final_rows)} | tiers={dict(tier_counts)} | sheet_synced={sheet_synced} | warns={len(warns)}")
    print(f"MD:  {md_path}")
    print(f"CSV: {csv_path}")
    for i, r in enumerate(final_rows[:12], 1):
        print(f"  {i:2d}. [{r['decision']:4s}] {r['modality']:8s} | {r['name']:24s} | {r['emd'][:34]} | {r['heat']}")
    if warns:
        print("WARNS:", warns)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-sync", action="store_true")
    ap.add_argument("--skip-blogs", action="store_true")
    args = ap.parse_args()
    asyncio.run(run_radar(no_sync=args.no_sync, skip_blogs=args.skip_blogs))
