#!/usr/bin/env python3
"""Fetch Google Trends related (rising) queries for a list of seeds."""
import json, sys, time, urllib.parse, urllib.request, http.cookiejar, random

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
opener.addheaders = [
    ("User-Agent", UA),
    ("Accept-Language", "en-US,en;q=0.9"),
    ("Accept", "application/json, text/plain, */*"),
]


def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            with opener.open(url, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last = e
            time.sleep(8 + i * 12)
    raise last


def strip_json(t):
    t = t.lstrip()
    if t.startswith(")]}'"):
        t = t[t.find("\n") + 1:]
    return json.loads(t)


def warm():
    try:
        get("https://trends.google.com/trends/?geo=US")
    except Exception as e:
        print("warm fail", e, file=sys.stderr)
    time.sleep(random.uniform(1.0, 2.0))


def explore(keyword, geo="US", timeframe="now 7-d"):
    req = {
        "comparisonItem": [{"keyword": keyword, "geo": geo, "time": timeframe}],
        "category": 0,
        "property": "",
    }
    q = urllib.parse.urlencode({"hl": "en-US", "tz": "-480", "req": json.dumps(req)})
    data = strip_json(get("https://trends.google.com/trends/api/explore?" + q))
    widgets = data.get("widgets", [])
    out = {"rising": [], "top": []}
    for w in widgets:
        if w.get("id") != "RELATED_QUERIES":
            continue
        token = w.get("token")
        wreq = json.dumps(w.get("request", {}))
        q2 = urllib.parse.urlencode({"hl": "en-US", "tz": "-480", "req": wreq, "token": token})
        wd = strip_json(get("https://trends.google.com/trends/api/widgetdata/relatedsearches?" + q2))
        ranked = wd.get("default", {}).get("rankedList", [])
        for i, rl in enumerate(ranked):
            items = []
            for item in rl.get("rankedKeyword", []):
                items.append({
                    "query": item.get("query"),
                    "value": item.get("value"),
                    "formatted": item.get("formattedValue"),
                    "link": item.get("link"),
                })
            if i == 0:
                out["top"] = items
            else:
                out["rising"] = items
    return out


if __name__ == "__main__":
    seeds = sys.argv[1:]
    warm()
    allres = {}
    for s in seeds:
        try:
            r = explore(s)
            allres[s] = r
            print(f"== {s}: rising={len(r['rising'])} top={len(r['top'])}", file=sys.stderr)
        except Exception as e:
            allres[s] = {"error": str(e)}
            print(f"== {s}: ERROR {e}", file=sys.stderr)
        time.sleep(random.uniform(6.0, 10.0))
    print(json.dumps(allres, ensure_ascii=False, indent=1))
