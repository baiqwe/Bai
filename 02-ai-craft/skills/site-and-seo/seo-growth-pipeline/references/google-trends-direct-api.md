# Google Trends "Related queries → Rising" without a browser (or pytrends)

Same two endpoints pytrends wraps, called directly with an explicit cookie jar.
Easier to debug than pytrends and survives schema drift better.

## Why the cookie warm-up exists

`GET https://trends.google.com/trends/explore?…` from a datacenter IP returns **429 on
the first hit**. The fix is *not* a proxy — it is a warm-up request on `/trends/` (which
returns 200 and plants cookies), then calling the internal JSON API with that same jar.

## The three-step recipe

```
1. GET https://trends.google.com/trends/                 → 200, fill CookieJar
2. GET /trends/api/explore?hl=en-US&tz=-480&req=<JSON>
```

`req` for step 2:

```json
{"comparisonItem":[{"keyword":"bmi calculator","geo":"US","time":"now 7-d"}],
 "category":0,"property":""}
```

From the step-2 response take `widgets[]`, find the widget whose `id == "RELATED_QUERIES"`,
and reuse **its** `token` and `request` verbatim for step 3.

Step-3 response:

- `default.rankedList[0]` → **TOP** queries (relative interest index)
- `default.rankedList[1]` → **RISING** queries (`value == 0` means *Breakout*)

## Parsing gotcha

Every response is prefixed with `)]}'` on the first line. Strip everything before the first
newline before `json.loads`, or you get a JSONDecodeError.

## Pacing

| Interval | Result |
|---|---|
| 2–5 s between seeds | 429s |
| 6–10 s between seeds | clean |
| on 429 | back off 8 s → 20 s → 32 s, then re-run the failed seeds in a separate call |

Drop a seed that still 429s. One missed seed is acceptable in a daily report; a stalled run
is not.

## Interpretation rules (the part that actually matters)

- **`rising == []` is a signal, not an error.** `ip tracker`, `speed test`, `website
  tracker` legitimately have nothing new — that is "mature / red ocean".
- **~70% of raw rising rows are noise.** Classify each row as brand / news-event /
  physical-product / copyrighted work / tool before it is allowed near a report table.
- **Bigger rising % is usually worse.** The value is a *relative* growth from a near-zero
  base, so a brand or a game launch shows `+40,000%`. The evaluable band is roughly
  **+40% to +350%** with a concrete tool intent. Order of judgement:
  plannable growth rate → tool intent → SERP.
- A rising row appearing for the first time against a 3,000-query history is a genuine
  demand-side new term; the same word floating up from a `top` list is not.

## Per-window independence

Fetch each timeframe in its own `try/except`. A window can come back **without a `total`
key** at all (observed on `past_7_days`) — skip that window and keep going rather than
aborting the whole run.

Totals also drift hard between runs: one source returned **1,646** rows for the 30-day
window one day and **5,068** for the same window the next. Never hardcode a total; always
reconcile fetched rows against the `total` you just received, and cap pagination
(`page > 400 → break`) so a bad total cannot spin forever.

## Companion: incremental translation cost cap

For a daily job over a growing corpus, translate only queries absent from the state file
and cap the work per run:

```python
to_translate = [k for k in new_sorted_by_value if k not in translations][:MAX_TRANSLATE]
pending = sum(1 for k in new_keys if k not in translations)
```

Surface `⏳ 待翻译 N 词（每日上限 600，会自动补齐）` in the report so a backlog looks
deliberate instead of looking like a bug. Prioritise by value so the most valuable words
are translated first when the backlog is deep.

