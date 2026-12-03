#!/usr/bin/env python3
import json, re, sys, time, random, urllib.parse, urllib.request, html

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def fetch(q):
    url = "https://www.bing.com/search?" + urllib.parse.urlencode(
        {"q": q, "setlang": "en", "cc": "us", "count": "10"})
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")


def parse(h):
    out = []
    for b in re.split(r'<li class="b_algo"', h)[1:11]:
        m = re.search(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not m:
            continue
        title = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
        cite = re.search(r'<cite[^>]*>(.*?)</cite>', b, re.S)
        dom = ""
        if cite:
            c = html.unescape(re.sub(r"<[^>]+>", "", cite.group(1))).strip()
            dom = c.split("/")[0]
        if not dom:
            d = re.search(r'https?://([^/"&]+)', html.unescape(m.group(1)))
            dom = d.group(1) if d else ""
        out.append({"title": title, "domain": dom})
    return out


if __name__ == "__main__":
    res = {}
    for q in sys.argv[1:]:
        try:
            r = parse(fetch(q))
        except Exception as e:
            r = []
            print("ERR", q, e, file=sys.stderr)
        res[q] = r
        print(f"== {q}: {len(r)}", file=sys.stderr)
        time.sleep(random.uniform(2.0, 3.5))
    print(json.dumps(res, indent=1, ensure_ascii=False))
