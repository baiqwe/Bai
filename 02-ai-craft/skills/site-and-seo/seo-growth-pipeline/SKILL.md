---
name: seo-growth-pipeline
description: "End-to-end SEO site growth — mine keyword/trend data into buildable site decisions (harvest, dedupe, translate, competition scoring), then run the off-page half: automated backlink submission across hundreds of platforms, Domain Rating (DR) monitoring, and daily cron reporting."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [seo, keyword-research, google-trends, site-building, backlinks, link-building, dr-monitoring, domcop, playwright, cron, marketing, data-extraction]
    related_skills: [development-methodologies, media-content, network-egress-diagnostics]
---

# SEO Growth Pipeline

Use when the user wants to **pick what site/tool to build from keyword data** (on-page half) or **build links to a live domain and track Domain Rating** (off-page half). Typical asks: "extract the words from <trend site>", "which of these are low competition", "分析这些词，看哪些适合建站", "submit backlinks", "check DR".

The two halves are one loop: research decides *what* to build, backlinks decide *how fast it ranks*. Do not treat them as separate tools — when a session starts with one half, check whether the other half is the actual next step.

```
Phase 1  Keyword/trend research   →  what to build (references/keyword-research.md)
Phase 2  Build the site/tool      →  one domain covering N long-tails
Phase 3  Backlink submission      →  links to the live domain (references/backlink-automation.md)
Phase 4  DR monitoring + report   →  daily cron, delivered to chat
```

## Phase 1 — Keyword & trend research (on-page / opportunity)

1. **Harvest** the raw data. Four channels, pick by source:
   - Spreadsheet → openpyxl/pandas.
   - JS-rendered trend site → pull its internal JSON API (curl page → grep route JS bundle → find query call → probe pageSize cap → paginate to `total`). See `references/spa-data-extraction.md`.
   - **Google Trends** → call the internal `explore` + `widgetdata/relatedsearches` API directly with a cookie warm-up; no browser, no pytrends. See `references/google-trends-direct-api.md`.
   - **Competitor sitemaps** → diff against yesterday's snapshot and mine the *new* URLs. Finds unranked, pre-trend demand that no keyword API will show you yet. See `references/sitemap-diff-monitoring.md`.
2. **Merge + dedupe** across signal types (`rising` vs `top`): key on lowercased query, keep highest value, union signal tags.
3. **Group by root keyword** to see which product-roots carry the most long-tails.
4. **Translate programmatically** (LLM batch via JSON-object mode, checkpoint per batch) — `scripts/batch_translate.py`. Never hand-translate 1000+ rows. For a **recurring/daily** job over a growing corpus, translate only queries missing from the state file and cap the work per run (e.g. 600, highest-value first), surfacing `⏳ 待翻译 N 词` in the report so a backlog reads as deliberate. Pattern: `references/google-trends-direct-api.md`.
   - **Seed the state before the first cron tick.** Write `state/seen.json` (and the translation map) from the corpus you already have. Otherwise day 1 classifies the entire backlog as new and the first report says something useless like "新增 4,296" — which reads as a broken pipeline, not a delta.
   - **Drain the backlog with a separate one-off script, not by raising the daily cap.** A `fill_translations.py` that only translates missing keys (no re-fetch) clears thousands of rows in a few minutes; the daily job then stays cheap and its cap keeps meaning "per-day work", not "how far behind we are".
5. **Score for buildability** (table below).
6. **Deliver** report + full dataset file + chat summary.

| Signal | Prefer | Avoid |
|--------|--------|-------|
| Demand shape | "root + scenario" (`sleep calculator`, `invoice generator free`) | bare mega-roots (`calculator`, `generator`) |
| Durability | evergreen tool words (calculators, converters, checkers) | trend spikes — traffic evaporates |
| Competition | niche/vertical roots | pure brand words (CapCut, Adobe Firefly, WinRAR) |
| Monetization | high-CPC clusters (finance, email-verify, legal, HR, SEO tools) | entertainment/low-CPC (maker, randomizer, picker) |
| Build cost | input→output tools (QR/barcode/invoice/converters) | heavy AI pipelines (video gen) unless API is ready |

**Tool-matrix tactic:** prefer ONE domain covering N low-competition long-tails (a "domain toolbox") over N single-keyword pages — concentrates authority and compounds.

Full workflow, deliverable notes, and 避坑 rules: `references/keyword-research.md`.

## Phase 2 — Backlink submission (off-page)

Two-phase strategy — **probe** every platform once for working URL-input forms (~8 min), then **submit** per-website only against working platforms (~3 min/site).

Non-negotiables:
- **Fresh page per platform** (`browser.newPage()` each attempt) — tab reuse causes cascading "Navigation interrupted" errors.
- **Click timeout 5s**, `scrollIntoView()` first, `Enter` fallback, log and move on — never retry a hidden submit button.
- **Skip login-walled platforms** (github, reddit, twitter, producthunt, g2, …) up front; ~80% of working forms sit on `/submit` or `/add`.
- **Dedup incrementally** and persist skip sets **in the script**, not just in docs — the #1 cause of re-submitting the same platforms.
- Resume with `scripts/submit-resume.js` (skip completed sites, incremental dedup, full DR report) after a timeout.

Full runbook — architecture, selectors, platform inventory, zombie platforms, CSV/Sheets imports, SQLite library, failure modes: `references/backlink-automation.md`.

## Phase 3 — DR monitoring

Ahrefs' free checker is login-walled and useless here. Use **DomCop OpenPageRank** via plain curl: parse "PageRank of N" and "Open PageRank X", convert to a 0-100 proxy (`PR*10 + OPR`). It is a **proxy, not Ahrefs DR** — say so when reporting. Details: `references/domcop-dr-checking.md`.

## Phase 4 — Daily automation & reporting

- Run the bot in **`no_agent=true` cron mode** so the scheduler executes the script directly (agent-driven runs hit tool-call limits and report `error` despite successful submissions).
- **A cron `script` is killed at 120 s by default.** An 8–12 h submission run in a blocking wrapper therefore fails every day — and if the child is orphaned it still finishes, so reports keep appearing while `last_status` says `error`. Never trust an `error` status alone; check whether the artifacts exist. Fix with `hermes config set cron.script_timeout_seconds 1200` **and** the detached-start + marker-based-deliver two-job pattern in `references/cron-job-config.md`.
- Report shape: ✅ 提交结果 count (done/total per site), 📈 DR 变化 vs previous day, failures with the reason.
- Expect **diminishing returns** as dedup accumulates — a shrinking daily count is the system working, not breaking.
- Cron parameters and management commands: `references/cron-job-config.md`.

## Deliverable & interaction preferences

- **Direct execution.** Do not open with analysis, recommendations, or summaries — start doing. "你直接执行" / "刚刚的任务你还没有干完" means drop planning and execute the original ask.
- **Tables in chat**, structured and scannable; lead with a ranked priority table.
- **Ship the full dataset as a file** (Excel, all rows: query + translation + root + category + volume + signal) via `MEDIA:` path — aggregate-only reports read as "you only got 40 words".
- **Explicit 避坑 sections**, not just opportunities.
- Check persistent memory for owned websites before asking which domains to promote.

## Reference map

| File | Contents |
|------|----------|
| `references/keyword-research.md` | Full on-page workflow: harvesting, dedupe, translation, scoring, deliverable notes, pitfalls |
| `references/spa-data-extraction.md` | Pulling data from a JS-rendered site's internal JSON API (oRPC envelope, pageSize cap, pagination, captcha fallback) |
| `references/sitemap-diff-monitoring.md` | Competitor sitemap diff harvest: merging site lists via AST, hashed snapshots, non-deterministic-truncation and multilingual-title pitfalls |
| `scripts/batch_translate.py` | Resume-capable LLM batch translator (JSON-object mode, per-batch checkpoint) |
| `references/backlink-automation.md` | Full off-page runbook: architecture, two-phase submission, platform inventory, dedup, resume, cron, failure modes |
| `references/domcop-dr-checking.md` | DR proxy via DomCop OpenPageRank curl API |
| `references/sqlite-backlink-library.md` | SQLite schema, CSV import, merge into `working_platforms.json` |
| `references/csv-multiline-parsing.md` | Multi-line CSV parsing for Chinese SEO exports |
| `references/importing-platforms-from-sheets.md` | Google Sheets / mybacklinks JSON import + dedup merge |
| `references/scraping-nextjs-playwright.md` | Scraping Next.js paginated apps |
| `references/v2ex-cookie-injection.md` | Cookie injection via `browser_console` (Netscape → JS) |
| `references/verified-working-platforms.md` | Verified submit platforms with DR and status |
| `references/zombie-platforms.md` | Platforms that submit but never verify, with triage |
| `references/cron-job-config.md` | Cron parameters and management commands |
| `scripts/submit-two-phase.js` | Reference Playwright implementation: probe → submit |
| `scripts/submit-resume.js` | Resume a timed-out run: skip completed sites, incremental dedup, DR report |

## Top pitfalls

- **A sudden drop in submission success across many platforms is usually egress IP reputation, not selectors.** Hundreds of the target platforms sit behind Cloudflare. When one edit to the script appears to "break everything at once", or many unrelated platforms start timing out / returning `Just a moment...` in the same run, stop editing selectors and audit the exit first: probe whether the egress geo/ASN has changed or the datacenter IP range got scored down. Use the `network-egress-diagnostics` skill (`scripts/egress-audit.sh`) — CF challenge-vs-block-vs-401 taxonomy and datacenter/residential classification. Resizing or re-regioning the VPS fixes more "mystery" backlink failures than any code change.
- **Under-fetching is silent.** Trend APIs default to a small page size. Compare fetched rows against the API's `total` and state the number out loud. Enumerate every dimension with `pageSize=1` first to learn the real totals.
- **Totals drift between runs — never hardcode them.** One source returned 1,646 rows for a 30-day window one day and **5,068** for the same window the next. Re-read `total` every run, fetch each timeframe in its **own try/except** (a window can come back with no `total` key at all — skip it, don't abort the run), and cap pagination (`page > 400 → break`) so a corrupt total cannot spin forever.
- **Bigger `rising` % is usually worse.** It is growth from a near-zero base, so brands and game launches show `+40,000%`. The evaluable band is roughly **+40% to +350%** with concrete tool intent, and ~70% of raw rising rows are noise (brand / news / physical product). Classify before anything reaches a report table — `references/google-trends-direct-api.md`.
- **Merged dedupe sets lose per-signal rows.** Deduping `top` ∪ `rising` on `query`/keep-max collapses rows and rewrites their signal tag. Filtering that merged set by signal under-counts (589 vs the API's 604 in one session). Fetch the single signal directly when the report is about that signal, and reconcile against its `total`.
- **`rising` ≠ `top`.** Growth index vs relative search index — never treat the scales as interchangeable.
- **Source `rootKeyword` grouping is noisy** (brand navigations cluster under unrelated roots). Filter by hand before trusting a bucket.
- **Aggregate-only deliverables look incomplete.** Ship the rows.
- **A "what's new since X" delta report needs its own noise filter, or the top is all brands.** Sorting a fresh-delta set by volume surfaces `glp 1 booster`, `caesars bonus code`, `ai video <celebrity>`, `product recall` — enormous numbers, zero build value. Score each new row on two axes before it reaches a table: (a) **tool intent** — does it carry `generator|calculator|converter|maker|editor|tracker|detector|downloader|checker|optimizer|summar|paraphras|rewrit|transl|planner|template|remover|upscal|resiz|compress|extractor|validator|analyzer`; (b) **noise class** — a regex over brand/game/sports/film/pharma/betting/news terms. Report the surviving clusters grouped by the user's build directions, and **state the noise share explicitly** (`含工具意图 N 条 / 疑似噪声 N 条`) so the reader can judge the corpus instead of trusting the leaderboard. Also distinguish "genuinely new in the window" from "first seen because the source just changed scope" — when one run's `first_seen` accounts for thousands of rows, that's a data-scope change, not three days of discovery, and saying so prevents a fake trend story.
- **Don't build a long-term site on a trend word** — label those "蹭流量" plays, and flag copyright/platform risk on downloader/去水印 tools.
- **Long-running submissions need a wait/poll loop**, not one blocking call; wrap `pkill` in `timeout` to avoid hangs.
- **Sitemap diffing: sort before you truncate.** Set iteration order differs between processes, so `set(list(urls)[:CAP])` keeps a different slice each run and reports thousands of phantom new URLs daily. Use `sorted(urls)[:CAP]`. Separately, multilingual sitemaps flood the title sample with `/en/ /de/ /zh-CN/` copies of one page — locale-strip before deduping and drop boilerplate titles (`sign in`, `登录`, `privacy`).
- **A diff job needs one baseline run before it goes live.** After merging site lists and wiring the cron, execute the monitor once manually. Until every site has a snapshot the report is empty ("首次建档 N 站"), which looks like a failure and invites someone to "fix" a pipeline that is working. Expect the first scheduled run after the baseline to be the first with real content — say so when handing off. Verify determinism by running it twice: the second run must report `0 新增`, and a deliberately tampered snapshot must then report exactly the number of hashes you removed.
- **Don't let one giant sitemap poison the whole report.** Sites with 100k+ URLs need a deterministic cap (`sorted(...)[:150000]`); a few of them will dominate the `新增 URL` total every day, so also surface per-site "更新最猛的站" and a spread of titles rather than only the aggregate number.
- **An `error` cron status often means delivery failed, not that the work failed.** Check whether report artifacts exist and are current before "fixing" the pipeline — a SIGTERM'd wrapper can orphan a healthy worker that finished hours later.
- **Verify a launcher detaches, without burning a real run.** Copy the script to a temp dir with paths substituted, swap in a fake worker that sleeps and writes a report, then confirm the child outlives the parent.

