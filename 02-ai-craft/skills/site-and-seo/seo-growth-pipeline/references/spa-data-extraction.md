# Extracting Data from JS-Rendered Sites (SPA internal JSON API)

Most modern "trends" / dashboard / directory sites are SPAs: the HTML is an empty shell and the real data arrives via a JSON API (often oRPC/tRPC/REST). `curl` on the page URL returns nothing useful. Reverse-engineer the API instead of trying to parse HTML.

## Technique

**1. Load the page in the browser tool**, then read the network resource timings to find the data endpoint:
```js
// browser_console expression
JSON.stringify(performance.getEntriesByType('resource')
  .map(r => r.name)
  .filter(n => /api|rpc|trend|list|query|data/.test(n)))
```
This surfaces endpoints like `https://pageserver.example.dev/rpc/web/trends/listRelated`.

**2. Learn the request shape.** Fetch the page's JS bundle and grep for the endpoint name / param names. **You can find the bundle without a browser** — `curl` the page HTML and pull the asset names straight out of it (faster and more reliable than resource-timing when you already have the URL):
```bash
curl -s "https://www.example.dev/zh/trends" -H "User-Agent: Mozilla/5.0" -o page.html
grep -oE 'assets/[a-zA-Z0-9_.-]+\.js' page.html | sort -u     # find the route bundle, e.g. trends-XXXX.js
curl -s "https://www.example.dev/assets/trends-XXXX.js" -o trends.js
grep -oE '.{200}listRelated.{400}' trends.js                  # queryOptions call: param names + enum arrays
```
The `grep` for the endpoint name reveals the exact call, e.g.
```js
re.web.trends.listRelated.queryOptions({input:{queryType, category, timeRange, q, page, pageSize}})
```
with the enum arrays defined nearby. Look for something like:
```js
re.web.trends.listRelated.queryOptions({input:{queryType, category, timeRange, q, page, pageSize}})
```
The valid values for each enum (categories, time ranges) are usually defined as arrays right next to it (e.g. `["all","ai-tools","productivity",...]`).

**3. Replay the call with curl (POST).** A GET often returns `405 METHOD_NOT_SUPPORTED` — you must POST. Send `Content-Type: application/json` plus `Referer` and `Origin` headers pointing at the site.
```bash
curl -s -X POST "https://pageserver.example.dev/rpc/web/trends/listRelated" \
  -H "Content-Type: application/json" \
  -H "Referer: https://www.example.dev/" \
  -H "Origin: https://www.example.dev" \
  -H "User-Agent: Mozilla/5.0 ..." \
  -d '{"json":{"queryType":"rising","category":"all","timeRange":"past_30_days","page":1,"pageSize":50}}'
```
**oRPC envelope gotcha:** oRPC endpoints wrap params in `{"json": {...}}`, not a bare object. If a bare body 400s, try the `json` wrapper.

**4. Paginate + save.** The response carries `{total, page, pageSize, items:[...]}`. Loop `page` until `len(items) >= total`, then dump to JSON.

**Find the pageSize cap before looping.** The UI default is often tiny (20 on EasyStarter) and the API rejects large values with `HTTP 400 Bad Request` — probe it. `pageSize=50` worked on EasyStarter; `100/200/500` all 400'd. When unsure, use 50. **Never trust the UI's default page size — this is the #1 cause of silently under-fetching and shipping an incomplete dataset.**

**⚠️ `HTTP 400` is not always a bad parameter — after a few hundred rapid requests it means "you are throttling me".** A full pull is ~4 windows × ~100 pages; around request ~400 the same endpoint that just returned 200 starts returning 400 on pages that are definitely valid. Don't chase this as a param bug and don't abort the whole run. Harden the fetcher instead:

```python
def call_api(**kw):                     # retry 400/429/5xx with linear backoff
    for a in range(6):
        try:
            return json.loads(urlopen(req, timeout=30).read())["json"]
        except urllib.error.HTTPError as e:
            if e.code in (400, 429, 500, 502, 503):
                time.sleep(2 * (a + 1))     # 2,4,6,8,10,12
                continue
            raise
        except Exception:
            time.sleep(2 * (a + 1))
    raise

# in the page loop:
time.sleep(0.2)                          # inter-page pacing prevents it outright
if page > 400: break                     # hard ceiling so a corrupt total can't spin
```

Wrap **each dimension in its own try/except** — a window can come back with no `total` key at all (observed: `past_7_days` returned an error envelope while `past_30_days` returned 5068). Skip that window, keep the rest, and print `fetched/total` per window so a partial pull is visible rather than silently shaping the report.

**Completeness check (mandatory).** After fetching, assert the unique count is in the same ballpark as the reported `total`, and print `fetched/total` per dimension. If your report only ever shows aggregate root counts while the source advertises hundreds of rows, you under-fetched — the user WILL notice and push back.

**Enumerate dimensions cheaply first.** `pageSize=1` returns the full `total` for that slice in one small response. Loop it across every `(queryType × timeRange × category)` combination to get exact counts before committing to pagination — ~40 one-row requests maps the whole dataset in seconds and tells you where the volume actually is. Do this *before* the bulk pull, not after.

**`queryType=all` = `top` ∪ `rising` in one pass** (EasyStarter: all=1646 = top 1042 + rising 604). Pulling `all` across each `timeRange` is the cheapest full-coverage route; dedupe on the lowercased `query` afterwards and keep the max `value`.

**⚠️ But never derive a per-signal dataset from that merged set.** The merge keeps one record per query and its `queryType` comes from whichever row had the larger `value`. A query that appears as both `top` and `rising` collapses into a single record — so filtering the merged set by `timeRange == past_30_days AND signal == rising` returned **589 instead of the API's 604**. Fifteen rows were silently lost, and it looked like an API discrepancy rather than a join bug. **When the deliverable is about one signal, fetch that signal directly** (`queryType=rising, timeRange=past_30_days`) and use the merged set only for cross-signal/global views. Cross-check any derived count against the `total` from a direct fetch of the same slice.

## Worked example — EasyStarter Google-Trends aggregator

- Page: `https://www.easystarter.dev/zh/trends`
- Endpoint: `POST https://pageserver.easystarter.dev/rpc/web/trends/listRelated`
- Body: `{"json":{"queryType":"rising|top","category":"<cat>","timeRange":"past_30_days","page":N,"pageSize":50}}`
- Categories: `all, ai-tools, productivity, design, developer, marketing, finance, education, lifestyle, utilities`
- timeRange: `past_7_days, past_30_days, past_90_days, past_12_months`
- Item fields: `query, queryType, value, rawValue, isBreakout, runDate, rootKeyword, category, subcategory`
- Scale: 30-day view = **1646** unique (top 1042 + rising 604). Across all four `timeRange`s (1468 / 1646 / 1646 / 1824) → **4701 unique queries** after dedupe. `queryType=all` returns top ∪ rising in one pass.
- pageSize cap: 50 (100 → HTTP 400).
- Deliverable lesson: an earlier pass listed only the ~43 **root aggregates**, which made a 4701-row dataset look like "~40 words" — the user pushed back with "有600多个呢，不止40多". Always deliver the full per-row dataset, not just root roll-ups.

## WeChat articles (mp.weixin.qq.com)

WeChat may serve a captcha page ("环境异常"). The article body is sometimes still present in the same HTML response:
```bash
curl -sL -A "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) ... Safari/604.1" "<url>" \
 | python3 -c "import sys,re,html; c=sys.stdin.read(); m=re.search(r'id=\"js_content\"[^>]*>(.*?)</div>\s*<script', c, re.S); print(re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',m.group(1)))).strip()[:3000] if m else 'no content')"
```
Use a mobile UA. If `js_content` isn't found, the article is genuinely gated — ask the user to paste it.

## Practical note

On boxes without a system pip (PEP 668), run analysis scripts that need third-party libs with `uv run --with openpyxl python3 script.py` (or `uv pip install`). Save downloads to `/tmp` first, transform, then write artifacts to a documents/output dir.

