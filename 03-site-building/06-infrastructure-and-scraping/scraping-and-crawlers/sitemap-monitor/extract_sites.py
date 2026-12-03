#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""提取三套 sitemap 监控的站点清单，合并去重。"""
import ast, json, re, os

out = []  # (name, domain, sitemap_url, category, priority, source)

def norm_domain(d):
    d = d.strip().lower()
    d = re.sub(r'^https?://', '', d)
    d = d.split('/')[0]
    d = re.sub(r'^www\.', '', d)
    return d

# ── 源1: personal 的 md 清单 ──
md = "/opt/data/ai_sitemap_monitor_list.md"
if os.path.exists(md):
    for line in open(md, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        parts = [p.strip() for p in line.split('|')]
        if len(parts) < 3:
            continue
        url = parts[2]
        if not url.startswith('http'):
            continue
        dom = norm_domain(parts[1] if parts[1] else url)
        out.append({"name": parts[0], "domain": dom, "sitemap": url,
                    "category": parts[6] if len(parts) > 6 else "",
                    "priority": 2, "source": "personal-md"})

# ── 源2/3: 从 py 源码用 AST 提取 SITES ──
def extract_sites_from_py(path):
    tree = ast.parse(open(path, encoding='utf-8').read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == 'SITES':
                    try:
                        return ast.literal_eval(node.value)
                    except Exception:
                        return []
    return []

# 源2: ai_gen_sites_monitor.py  -> (domain, category, sitemap_url)
p2 = "/opt/data/ai_seo_research/ai_gen_sites_monitor.py"
for t in extract_sites_from_py(p2):
    if len(t) >= 3:
        out.append({"name": t[0], "domain": norm_domain(t[0]), "sitemap": t[2],
                    "category": t[1], "priority": 2, "source": "dev"})

# 源3: sitemap_monitor_v4.py -> (name, url, sitemap, category, priority)
p3 = "/opt/data/sitemap_monitor/sitemap_monitor_v4.py"
for t in extract_sites_from_py(p3):
    if len(t) >= 5:
        out.append({"name": t[0], "domain": norm_domain(t[1]), "sitemap": t[2],
                    "category": t[3], "priority": t[4], "source": "work-v4"})

# ── 合并去重：按 sitemap URL（归一化）优先，其次 domain ──
merged = {}
def key(s):
    u = s["sitemap"].strip().lower().rstrip('/')
    return u

for s in out:
    k = key(s)
    if k in merged:
        m = merged[k]
        # 合并来源、保留最高优先级、补全字段
        if s["source"] not in m["source"]:
            m["source"] += "+" + s["source"]
        m["priority"] = max(m["priority"], s["priority"])
        if not m["category"] and s["category"]:
            m["category"] = s["category"]
    else:
        merged[k] = dict(s)

sites = list(merged.values())
# 再按 domain 去重（同一站不同 sitemap 路径只留一个，优先 sitemap 含 index 的）
by_dom = {}
for s in sites:
    d = s["domain"]
    if d not in by_dom:
        by_dom[d] = s
    else:
        # 更偏好能递归的 index
        if 'index' in s["sitemap"].lower() and 'index' not in by_dom[d]["sitemap"].lower():
            by_dom[d] = s

final = sorted(by_dom.values(), key=lambda x: (-x["priority"], x["domain"]))

os.makedirs("/opt/data/sitemap_monitor/unified", exist_ok=True)
json.dump(final, open("/opt/data/sitemap_monitor/unified/sites.json", "w"), ensure_ascii=False, indent=1)

print("原始条目:", len(out))
print("按sitemap去重:", len(sites))
print("按域名去重后:", len(final))
from collections import Counter
print("来源分布:", Counter(s["source"] for s in final))
print("优先级分布:", Counter(s["priority"] for s in final))
print("\n前15个:")
for s in final[:15]:
    print(f"  P{s['priority']} {s['domain']:28s} {s['category'][:16]:16s} {s['sitemap'][:60]}")
print("\n分类数:", len(set(s['category'] for s in final)))
