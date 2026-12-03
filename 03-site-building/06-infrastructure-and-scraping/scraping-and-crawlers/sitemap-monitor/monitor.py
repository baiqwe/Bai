#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一 AI 站点 Sitemap 监控 v5
- 合并 dev / personal / work 三套清单（303 站）
- aiohttp 异步抓取 + sitemap index 递归
- 哈希快照 diff（省磁盘）
- 新增 URL 抓 <title>，聚合关键词
- 输出 Markdown 日报，同时打印到 stdout（供 cron no_agent 投递）
"""
import asyncio, hashlib, json, os, re, sys, gzip
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import aiohttp

BASE = Path(os.environ.get("UNIFIED_BASE", "/opt/data/sitemap_monitor/unified"))
STATE = BASE / "state"
REPORTS = BASE / "reports"
SITES_FILE = Path(os.environ.get("UNIFIED_SITES_FILE", str(BASE / "sites.json")))
TEST_LIMIT = int(os.environ.get("UNIFIED_LIMIT", "0") or 0)
STATE.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)

MAX_URLS_PER_SITE = 150000
MAX_SHARDS = 40
MAX_TITLES_PER_SITE = 12
CONCURRENCY = 20
TIMEOUT = 25

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

NOISE = re.compile(
    r"privacy|terms|legal|cookie|careers?|jobs?|about|contact|login|sign\s*in|sign\s*up|"
    r"register|pricing|plans?|refund|support|help|faq|status|security|dmca|gdpr|"
    r"affiliate|partner|press|newsroom|investor|sitemap|robots|404|page-not-found|"
    r"^\W*$|^\d+$", re.I)

def h5(u: str) -> str:
    return hashlib.blake2b(u.encode("utf-8", "ignore"), digest_size=5).hexdigest()

def safe_name(d: str) -> str:
    return re.sub(r"[^\w.-]", "_", d)

async def fetch(session, url, timeout=TIMEOUT, binary=False):
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout),
                               allow_redirects=True, ssl=False) as r:
            if r.status != 200:
                return None
            raw = await r.read()
            if url.endswith(".gz") or raw[:2] == b"\x1f\x8b":
                try: raw = gzip.decompress(raw)
                except Exception: pass
            return raw if binary else raw.decode("utf-8", "replace")
    except Exception:
        return None

async def fetch_sitemap(session, url, depth=0):
    """返回 URL 集合；递归 sitemap index。"""
    txt = await fetch(session, url)
    if not txt:
        return set()
    locs = [l.strip() for l in re.findall(r"<loc>(.*?)</loc>", txt, re.I | re.S) if l.strip()]
    if not locs:
        return set()
    is_index = bool(re.search(r"<sitemapindex|<sitemap\b", txt, re.I)) or all(
        l.endswith(".xml") or ".xml" in l for l in locs[:5])
    if is_index and depth < 2:
        urls, seen = set(), 0
        for loc in locs[:MAX_SHARDS]:
            if seen >= MAX_URLS_PER_SITE: break
            sub = await fetch_sitemap(session, loc, depth + 1)
            seen += len(sub)
            urls |= sub
        return set(sorted(urls)[:MAX_URLS_PER_SITE])
    return {l for l in sorted(locs)[:MAX_URLS_PER_SITE] if l.startswith("http")}

def load_state(dom):
    p = STATE / f"{safe_name(dom)}.json"
    if p.exists():
        try: return json.loads(p.read_text())
        except Exception: return {}
    return {}

def save_state(dom, data):
    p = STATE / f"{safe_name(dom)}.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(p)

TITLE_NOISE = re.compile(
    r"^(sign\s*in|sign\s*up|log\s*in|log\s*out|register|registrati|anmelden|connexion|"
    r"iniciar|entrar|登录|注册|サインイン|로그인|تسجيل)|privacy|terms of|legal notice|"
    r"cookie|page not found|404", re.I)

def extract_title(html, url):
    if not html: return ""
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if not m:
        m = re.search(r'property=["\']og:title["\'][^>]*content=["\'](.*?)["\']', html, re.I | re.S)
    if not m: return ""
    t = re.sub(r"<[^>]+>", "", m.group(1))
    t = re.sub(r"\s+", " ", t).strip()
    return t[:140]

def url_words(u):
    """从 URL 路径提取有意义的词。"""
    try:
        path = re.sub(r"^https?://[^/]+", "", u)
    except Exception:
        path = u
    path = re.sub(r"\.(html?|php|aspx?|jsp)$", "", path, flags=re.I)
    toks = re.split(r"[/_\-]+", path)
    out = []
    for t in toks:
        t = re.sub(r"[^A-Za-z0-9 ]", " ", t).strip().lower()
        if not t or len(t) < 3 or t.isdigit(): continue
        if NOISE.search(t): continue
        if t in {"www", "com", "net", "org", "app", "ai", "io", "co"}: continue
        out.append(t)
    return out

def kw_from_title(t):
    if not t: return []
    t = re.sub(r"\s*[|\-–—]\s*.*$", "", t)  # 去掉品牌后缀
    words = re.findall(r"[A-Za-z][A-Za-z0-9']+", t.lower())
    return [w for w in words if len(w) >= 4 and not NOISE.search(w)]

async def check_site(session, sem, site):
    dom = site["domain"]
    async with sem:
        urls = await fetch_sitemap(session, site["sitemap"])
    if not urls:
        return None
    cur = {h5(u) for u in urls}
    st = load_state(dom)
    prev = set(st.get("hashes", []))
    new_urls = []
    if prev:
        new_urls = [u for u in urls if h5(u) not in prev]
    # 保存状态
    save_state(dom, {"hashes": sorted(cur), "count": len(cur),
                     "updated": datetime.now(timezone.utc).isoformat()})
    if not new_urls:
        return {"site": site, "total": len(urls), "new": 0, "titles": [], "kws": [], "first": not prev}

    new_urls = sorted(new_urls)
    # 采样：跨语言变体去重后均匀取样，避免 12 个标题全是同一页的不同语种
    seen_paths, picks = set(), []
    for u in new_urls:
        p = re.sub(r"^(https?://[^/]+)/(?:[a-z]{2}(?:[-_][a-z]{2})?)(/|$)", r"\1\2", u, flags=re.I)
        if p in seen_paths: continue
        seen_paths.add(p)
        picks.append(u)
    if len(picks) > MAX_TITLES_PER_SITE:
        step = len(picks) / MAX_TITLES_PER_SITE
        picks = [picks[int(i * step)] for i in range(MAX_TITLES_PER_SITE)]

    titles, kws, seen_titles = [], [], set()
    async with sem:
        for u in picks:
            html = await fetch(session, u, timeout=12)
            t = extract_title(html, u)
            if t and not TITLE_NOISE.search(t):
                key = re.sub(r"\W+", " ", t.lower())[:50]
                if key not in seen_titles:
                    seen_titles.add(key)
                    titles.append((t, u, dom, site["category"]))
                    kws.extend(kw_from_title(t))
            kws.extend(url_words(u))
    return {"site": site, "total": len(urls), "new": len(new_urls),
            "titles": titles, "kws": kws, "first": not prev}

async def main():
    sites = json.loads(SITES_FILE.read_text())
    if TEST_LIMIT:
        sites = sites[:TEST_LIMIT]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sem = asyncio.Semaphore(CONCURRENCY)
    conn = aiohttp.TCPConnector(limit=CONCURRENCY, force_close=True, ssl=False)
    async with aiohttp.ClientSession(headers=HEADERS, connector=conn) as session:
        results = await asyncio.gather(*[check_site(session, sem, s) for s in sites],
                                       return_exceptions=True)
    ok = [r for r in results if isinstance(r, dict)]
    reachable = [r for r in ok if r["total"] > 0]
    changed = [r for r in reachable if r["new"] > 0]
    total_new = sum(r["new"] for r in changed)
    first_run = [r for r in reachable if r.get("first")]

    # 分类统计
    by_cat = defaultdict(lambda: {"sites": 0, "ok": 0, "changed": 0, "new": 0})
    for r in reachable:
        c = r["site"]["category"] or "未分类"
        by_cat[c]["sites"] += 1; by_cat[c]["ok"] += 1
        if r["new"] > 0:
            by_cat[c]["changed"] += 1; by_cat[c]["new"] += r["new"]

    all_kw = Counter()
    for r in changed: all_kw.update(r["kws"])

    # 新增页面标题（按站点新量排序）
    all_titles = []
    for r in sorted(changed, key=lambda x: -x["new"]):
        all_titles.extend(r["titles"])

    L = []
    L.append(f"# 🤖 AI站点 Sitemap 统一日报 — {today}")
    L.append("")
    L.append(f"> 监控 **{len(sites)}** 站（三套合并去重） | 可达 **{len(reachable)}** | "
             f"更新 **{len(changed)}** | 新增 **{total_new:,}** URL"
             + (f" | 首次建档 **{len(first_run)}** 站" if first_run else ""))
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 📊 总览")
    L.append("")
    L.append("| 指标 | 数值 |")
    L.append("|:---|---:|")
    L.append(f"| 监控站点 | {len(sites)} |")
    L.append(f"| 成功抓取 | {len(reachable)} |")
    L.append(f"| 有更新 | {len(changed)} |")
    L.append(f"| 新增 URL | {total_new:,} |")
    L.append(f"| 失败/无sitemap | {len(sites)-len(reachable)} |")
    L.append("")
    L.append("### 分类动态（Top 15）")
    L.append("")
    L.append("| 类别 | 站点 | 更新 | 新增URL |")
    L.append("|:---|--:|--:|--:|")
    for c, v in sorted(by_cat.items(), key=lambda x: -x[1]["new"])[:15]:
        if v["new"] == 0: continue
        L.append(f"| {c} | {v['ok']} | {v['changed']} | +{v['new']:,} |")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 🆕 新增页面标题（别人在做什么新内容）")
    L.append("")
    if all_titles:
        for t, u, dom, cat in all_titles[:40]:
            L.append(f"- **{t}** — `{dom}` ({cat})")
    else:
        L.append("_今日无新增标题_")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 🔑 新增页面关键词聚合")
    L.append("")
    if all_kw:
        top = [(k, c) for k, c in all_kw.most_common(60) if c >= 2 and len(k) >= 4]
        # 词组（bigram）也统计
        for i in range(0, min(len(top), 40), 4):
            row = " · ".join(f"`{k}`({c})" for k, c in top[i:i+4])
            L.append(f"- {row}")
    else:
        L.append("_今日无关键词_")
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 🆕 更新最猛的站")
    L.append("")
    L.append("| 站点 | 类别 | 新增 | 总URL |")
    L.append("|:---|:---|--:|--:|")
    for r in sorted(changed, key=lambda x: -x["new"])[:20]:
        L.append(f"| `{r['site']['domain']}` | {r['site']['category']} | +{r['new']:,} | {r['total']:,} |")
    L.append("")
    L.append("---")
    L.append("")
    L.append(f"*数据源：{SITES_FILE} ｜ 生成 {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}*")

    report = "\n".join(L)
    (REPORTS / f"{today}.md").write_text(report, encoding="utf-8")
    print(report)

if __name__ == "__main__":
    asyncio.run(main())
