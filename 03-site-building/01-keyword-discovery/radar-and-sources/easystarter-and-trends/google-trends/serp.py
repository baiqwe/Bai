#!/usr/bin/env python3
import json, re, sys, time, random, urllib.parse, urllib.request, http.cookiejar, html

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
op.addheaders = [("User-Agent", UA), ("Accept-Language", "en-US,en;q=0.9"),
                 ("Accept", "text/html,application/xhtml+xml")]


def fetch(q):
    url = "https://www.google.com/search?" + urllib.parse.urlencode(
        {"q": q, "hl": "en", "gl": "us", "num": "10", "pws": "0"})
    with op.open(url, timeout=25) as r:
        return r.read().decode("utf-8", "replace")


def parse(h):
    if "unusual traffic" in h or "recaptcha" in h.lower():
        return None
    out = []
    # split result blocks
    blocks = re.split(r'<div class="[^"]*?"?[^>]*data-hveid=', h)
    for b in blocks[1:]:
        m = re.search(r'<a href="/url\?q=([^&"]+)', b) or re.search(r'<a href="(https?://[^"]+)"', b)
        t = re.search(r'<h3[^>]*>(.*?)</h3>', b, re.S)
        if m and t:
            link = urllib.parse.unquote(m.group(1))
            if "google.com" in link:
                continue
            title = html.unescape(re.sub(r"<[^>]+>", "", t.group(1))).strip()
            out.append({"title": title, "url": link})
        if len(out) >= 10:
            break
    return out


if __name__ == "__main__":
    res = {}
    op.open("https://www.google.com/ncr", timeout=25).read()
    for q in sys.argv[1:]:
        try:
            r = parse(fetch(q))
        except Exception as e:
            r = None
            print("ERR", q, e, file=sys.stderr)
        res[q] = r
        print(f"== {q}: {'BLOCKED' if r is None else len(r)}", file=sys.stderr)
        time.sleep(random.uniform(2.5, 4.5))
    print(json.dumps(res, indent=1, ensure_ascii=False))
