# Competitor Sitemap Diff — "what are others shipping this week?"

A harvest channel orthogonal to keyword APIs: watch a pool of competitor/product
sitemaps, diff against yesterday's snapshot, and mine the **new** URLs for
keyword demand. Rationale: a page someone else just published is a demand signal
they already paid to validate. Complements `spa-data-extraction.md` (which pulls
ranked trend lists) — this one finds *unranked, pre-trend* content.

Use when the user says "看看别人在做什么新页面", "监控竞品上新", or wants a
repeatable daily opportunity feed rather than a one-off keyword pull.

## Pipeline

```
site list (merged, deduped)
   → fetch sitemap.xml (recurse sitemap index)
   → hash URL set, diff vs state/
   → fetch <title> of a sample of new URLs
   → aggregate keywords (URL path + title)
   → Markdown report to stdout (cron no_agent delivers it)
```

## Merging several existing site lists

When consolidating two or three monitor scripts that each hardcode a `SITES`
literal, **do not import them** (module-level side effects, network calls). Parse
with `ast`:

```python
import ast
def extract_sites(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "SITES" for t in node.targets
        ):
            try: return ast.literal_eval(node.value)
            except Exception: return []
    return []
```

Then normalise: short-circuit dedupe by sitemap URL, then by bare domain
(strip scheme, `www.`, path). Prefer the variant whose sitemap URL contains
`index` — it recurses and yields more. Keep `max(priority)` and concatenate the
`source` tags so overlap is visible. A real run: **467 entries → 338 unique
sitemaps → 303 unique domains**, with 30+ sites present in all three sources.

## Snapshot storage

Store **hashes**, not URLs — a 150k-URL sitemap is ~12 MB of text but ~2 MB of
10-char blake2b hex.

```python
def h5(u): return hashlib.blake2b(u.encode("utf-8", "ignore"), digest_size=5).hexdigest()
```

State file per domain: `{"hashes": sorted(...), "count": n, "updated": iso}`.
Write via temp file + `replace()` so a killed run can't corrupt state.

## Pitfalls (both cost real false positives)

### 1. Non-deterministic truncation → phantom "new URLs"

`set` iteration order is not stable across processes. If you cap a huge sitemap
with `set(list(urls)[:CAP])`, each run keeps a *different* slice, so the diff
reports thousands of "new" URLs every day.

```python
# WRONG — order is arbitrary, diff is garbage
return set(list(urls)[:MAX_URLS_PER_SITE])
# RIGHT — deterministic slice, stable diffs
return set(sorted(urls)[:MAX_URLS_PER_SITE])
```

Symptom seen: removing 5 hashes from a 60k snapshot produced a report claiming
**+7,663 new URLs**.

### 2. Multilingual sitemaps drown the title sample

Sites with 20 locales publish the same page under `/en/`, `/de/`, `/zh-CN/`…, so
"sample the first 12 new URLs" returns `Sign in`, `登录`, `サインイン`, ログイン —
useless. Two filters, both needed:

- **Locale-strip before de-duplicating** the sample, so one page in 17 languages
  counts once:
  ```python
  p = re.sub(r"^(https?://[^/]+)/(?:[a-z]{2}(?:[-_][a-z]{2})?)(/|$)", r"\1\2", u, flags=re.I)
  ```
- **Drop boilerplate titles** (`sign in|sign up|log in|register|登录|注册|privacy|
  terms of|cookie|404`) and dedupe survivors on a normalised 50-char prefix.

Also sample **evenly across** the new-URL list (`step = len(picks)/N`) instead of
taking the head, otherwise you only ever see the alphabetically-first pages.

## Keyword extraction

Two sources per new URL, then a shared noise filter:

- URL path tokens (`split on [/_-]`, drop `<3` chars, digits, and noise words)
- `<title>` words (strip the `| Brand` / `- Brand` suffix first)

Noise regex covers `privacy|terms|legal|cookie|careers|jobs|about|contact|login|
signin|signup|register|pricing|plans|refund|support|help|faq|status|security|dmca|
affiliate|press|investors|sitemap|robots|404`. Only surface keywords with count ≥ 2
and length ≥ 4 — singletons are almost always one-off URL slugs.

## Operational notes

- `aiohttp` + `asyncio.Semaphore(20)`; 303 sites finish in a couple of minutes.
  Batch `asyncio.gather` if you need to keep memory flat.
- sitemap index recursion: cap depth at 2 and shards at ~40, and stop early once
  you hit the per-site URL cap.
- Wrap `fetch` so gzip is decompressed by magic bytes (`raw[:2] == b"\x1f\x8b"`),
  not just by `.gz` suffix — many CDNs gzip without the extension.
- First run for a site is a **baseline**, not news: mark it `first: True` and
  report it separately ("首次建档 N 站"), never as "new pages".
- Wire into cron as `no_agent` with `cron.script_timeout_seconds` raised (see
  `cron-job-config.md`) — a full sweep exceeds the 120 s default.
- Keep a `UNIFIED_LIMIT` / `UNIFIED_BASE` env override so you can sandbox-test on
  10 sites in a temp dir without polluting the real state.

