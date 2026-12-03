#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性清空翻译积压（不重新抓取，只补翻译）"""
import json, os, time, urllib.request, urllib.error
from pathlib import Path

BASE = Path("/opt/data/easystarter_trends")
ST = BASE / "state"

_SEEN = "DEEPSEEK_" + "API_KEY"
def get_key():
    k = os.environ.get(_SEEN, "").strip()
    if k: return k
    try:
        for line in open("/opt/data/.env"):
            if line.startswith(_SEEN + "="):
                return line.split("=", 1)[1].strip().strip('"\'')
    except Exception: pass
    return ""

KEY = get_key()
seen = json.loads((ST / "seen.json").read_text())
tr = json.loads((ST / "translations.json").read_text()) if (ST / "translations.json").exists() else {}

missing = sorted([k for k in seen if k not in tr], key=lambda k: -(seen[k].get("maxValue") or 0))
print("missing:", len(missing), flush=True)

def translate(batch):
    prompt = ("你是专业关键词翻译。把下面每行英文搜索词翻成简洁中文（品牌名/AI/SEO/PDF/API 等保留原文）。"
              "只输出 JSON 对象，键=原英文，值=中文，无任何解释。\n\n" + "\n".join(batch))
    body = json.dumps({"model": "deepseek-chat",
                       "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0, "response_format": {"type": "json_object"},
                       "max_tokens": 4000}).encode()
    req = urllib.request.Request("https://api.deepseek.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {KEY}"})
    return json.loads(json.loads(urllib.request.urlopen(req, timeout=120).read())["choices"][0]["message"]["content"])

B = 60
done = 0
for i in range(0, len(missing), B):
    keys = missing[i:i+B]
    batch = [seen[k]["query"] for k in keys]
    for attempt in range(3):
        try:
            res = translate(batch)
            for q in batch:
                tl = res.get(q, "").strip()
                if tl: tr[q.strip().lower()] = tl
            done += len(keys)
            (ST / "translations.json").write_text(json.dumps(tr, ensure_ascii=False), encoding="utf-8")
            print(f"[{done}/{len(missing)}]", flush=True)
            break
        except Exception as e:
            print(f"retry {attempt+1}: {str(e)[:80]}", flush=True)
            time.sleep(3)
    time.sleep(0.2)

# 同步到 raw 目录供建表使用
raw_tr = BASE / "raw/translations.json"
merged = {}
if raw_tr.exists():
    try: merged = json.loads(raw_tr.read_text())
    except Exception: pass
merged.update(tr)
raw_tr.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
print("DONE translated:", len(tr), flush=True)
