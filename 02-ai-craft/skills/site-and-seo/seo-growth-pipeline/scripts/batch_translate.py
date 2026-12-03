#!/usr/bin/env python3
"""Resume-capable batch translator for keyword datasets.

Reads a JSON file of items, extracts an English keyword field, and translates
every unique value to Chinese via a DeepSeek/OpenAI-compatible chat API.
Writes the {english_lower: 中文} cache after EVERY batch, so a crash/interrupt
resumes instead of restarting.

Proven at ~4700 terms (~79 batches of 60) in a few minutes.

Usage:

Defaults: key_field="query", cache.json=/tmp/translations.json

Input shapes accepted:
    {"items": [{"query": "...", ...}]}   or   [{"query": "..."}, ...]   or   ["a","b"]
"""
import json, os, sys, time, urllib.request

if not KEY:
    sys.exit("set DEEPSEEK_API_KEY (or OPENAI_API_KEY)")


src = sys.argv[1]
field = sys.argv[2] if len(sys.argv) > 2 else "query"
out = sys.argv[3] if len(sys.argv) > 3 else "/tmp/translations.json"

raw = json.load(open(src))
items = raw["items"] if isinstance(raw, dict) and "items" in raw else raw
queries = [it[field] if isinstance(it, dict) else it for it in items]

seen, uniq = set(), []
for q in queries:
    k = str(q).strip().lower()
    if k and k not in seen:
        seen.add(k); uniq.append(str(q))

cache = json.load(open(out)) if os.path.exists(out) else {}
todo = [q for q in uniq if q.strip().lower() not in cache]
print(f"total {len(uniq)}, todo {len(todo)}, cached {len(cache)}", flush=True)


def translate(batch):
    prompt = (
        "你是专业的关键词翻译。将下面每一行英文搜索关键词翻译成简洁准确的中文"
        "（品牌名/技术词如 ChatGPT、AI、SEO、PDF、API 可保留原文）。"
        "只输出一个 JSON 对象，键是原始英文，值是中文翻译，不要任何解释。\n\n"
        + "\n".join(batch)
    )
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }).encode()
    req = urllib.request.Request(API, data=body, headers={
    txt = json.loads(urllib.request.urlopen(req, timeout=120).read())
    return json.loads(txt["choices"][0]["message"]["content"])


i = 0
while i < len(todo):
    batch = todo[i:i + BATCH]
    for attempt in range(4):
        try:
            res = translate(batch)
            for q in batch:
                cache[q.strip().lower()] = (res.get(q) or "").strip() or q
            json.dump(cache, open(out, "w"), ensure_ascii=False, indent=0)  # checkpoint
            print(f"[{i+len(batch)}/{len(todo)}] ok", flush=True)
            break
        except Exception as e:
            print(f"[{i+len(batch)}] attempt {attempt+1} err: {e}", flush=True)
            time.sleep(3)
    else:
        for q in batch:                      # give up on this batch, keep raw
            cache.setdefault(q.strip().lower(), q)
        json.dump(cache, open(out, "w"), ensure_ascii=False, indent=0)
    i += BATCH

print("DONE total translated:", len(cache), flush=True)

