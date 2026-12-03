<!-- Absorbed from the former `seo-keyword-research` skill into `seo-growth-pipeline`. Paths below are relative to the seo-growth-pipeline skill root. -->


# SEO Keyword & Trend Research

Use when the user wants to **find hot/low-competition keywords and turn them into build decisions** for SEO sites, 出海工具站, or AI-tool landing pages. Typical asks: "extract the words from <trend site>", "which of these are low competition", "分析这些词，看哪些适合建站", "find 0-1 opportunities".

## When to Use

- User shares a keyword list (xlsx/csv), a Google Trends screenshot, or a trend-aggregator URL and asks what to build
- User wants competition/opportunity analysis on keywords
- User wants a report + a full translated dataset for site planning

## Workflow

1. **Harvest the raw data.** If it's a spreadsheet, read it (openpyxl/pandas). If it's a JS-rendered "trends" site whose table loads dynamically, pull from its internal JSON API — see `references/spa-data-extraction.md` (curl page HTML → grep the route JS bundle → find the query call → probe pageSize cap → paginate to `total`). **Verify the fetched row count against the API's `total` before moving on** — under-fetching is the #1 silent failure.
2. **Merge + dedupe.** If the source has multiple signal types (e.g. `rising` vs `top`), fetch both, key on the lowercased query, and keep the record with the highest value (union the signal tags). Result is a single de-duplicated set.
3. **Group by root keyword.** Almost all trend aggregators tag each query with a `rootKeyword`. Group by it to see which product-roots have the most downstream long-tails.
4. **Translate programmatically, not by hand.** 1000+ queries is too many to hand-translate. Two options:
   - **(a) LLM batch translation — preferred for full coverage.** Batch ~60 queries per call to the DeepSeek/OpenAI-compatible chat API with `response_format: {"type":"json_object"}`, prompt for an `{english: 中文}` map. Write the cache to disk *after every batch* so a crash resumes instead of restarting. 4701 terms ≈ 79 calls ≈ a few minutes. Ready-made, resume-capable: `scripts/batch_translate.py`.
   - **(b) Regex phrase/root dictionary** for a fast-but-lossy pass (`generator→生成器`, `ai→AI`, `free→免费`).
   Either way, translate roots + categories fully.
5. **Score for buildability** (framework below).
6. **Deliver three things:** (a) a Markdown report with a prioritized table + the framework reasoning, (b) an Excel with ALL rows (English query + Chinese translation + root + category + volume + signal), (c) a short chat summary table. This user reads chat tables and wants the full dataset as an attachment — send both files.

## Buildability Scoring Framework

| Signal | Prefer | Avoid |
|--------|--------|-------|
| Demand shape | "root + scenario" (`sleep calculator`, `invoice generator free`) | bare mega-roots (`calculator`, `generator` alone) |
| Durability | evergreen tool words (calculators, converters, checkers) | trend spikes (`1980s photo prompt`, celeb face-swap) — traffic evaporates |
| Competition | niche/vertical roots | pure brand words (CapCut, Adobe Firefly, Picsart, WinRAR) — navigational, owned by big players |
| Monetization | high-CPC clusters (finance, email-verify, legal, HR, SEO tools) | entertainment/low-CPC (`maker`, `randomizer`, `picker`) |
| Build cost | input→output tools (QR/barcode/invoice/converters) | heavy AI pipelines (video gen) unless API is ready |

**Tool-matrix tactic:** prefer building ONE domain that covers N low-competition long-tails (e.g. a "domain toolbox" or "AI image toolbox") over N single-keyword pages — concentrates domain authority and doubles SEO effect.

**Best single high-value plays** seen in AI-keyword space: AI image expand/enhance (`uncrop`, `image expander`, `photo enhancer`) —接 Replicate/FAL API；financial calculator matrices (`roi calculation`) — evergreen + high CPC + low build cost；citation/paraphraser/summarizer tools — student+work dual demand.

## Deliverable Notes (this user)

- Prefers **tables** in chat, structured and scannable. Lead with a ranked priority table, then per-direction detail.
- Wants the **full dataset as a file** (Excel with translations), delivered via `MEDIA:` path alongside the report.
- Wants explicit **避坑 (what NOT to build)** sections, not just opportunities.
- **Deliver EVERY row, not just root roll-ups.** Send the complete per-keyword dataset (English + 中文 translation + root + category + signal + value) as the attachment, with multiple sheets (all-words + one per direction). A report that shows only aggregate root counts reads as "you only got 40 words" even when you harvested thousands — this exact mistake drew a correction.

## Pitfalls

- **Under-fetching is silent and common.** Trend sites default to a small page size (20) and cap the API (50 here). If you don't paginate to the API's `total`, you ship a truncated dataset that still "looks" plausible. Always compare fetched vs `total` and say the number out loud.
- **Aggregate-only deliverables read as incomplete.** Reporting root-keyword roll-ups without the underlying rows makes a thousands-row harvest look tiny. Ship the rows.
- **Source "rootKeyword" grouping is noisy.** Aggregators cluster unrelated brand navigations under a root (e.g. `winrar`, `gamebanana` under `voice changer`; `chat`, `adobe firefly` under `image expander`). Filter brand/navigational noise by hand before trusting a bucket.
- **`rising` ≠ `top`.** Rising values are growth percentages/index (spiky, can be "breakout"); top values are a relative search index. Do not treat the two scales as interchangeable — label them clearly in the report.
- **Don't build a long-term site on a trend word.** Call these out separately as "蹭流量" plays.
- **Copyright/platform risk** on video-download / 去水印 / fanart tools — flag it, don't recommend as a primary play.
- Two-layer output beats a single dump: a curated report for decisions + a raw spreadsheet for reference.

## References

- `references/spa-data-extraction.md` — how to pull data from a JS-rendered site's internal JSON API (curl page HTML → grep route JS bundle → find the query call → probe pageSize cap → paginate to `total`, oRPC envelope, WeChat captcha fallback). Used to harvest the EasyStarter Google-Trends aggregator.
- `scripts/batch_translate.py` — resume-capable batch translator (LLM API, JSON-object mode, per-batch checkpoint). Run it over a harvested keyword JSON to produce the `{english: 中文}` map for the deliverable.

