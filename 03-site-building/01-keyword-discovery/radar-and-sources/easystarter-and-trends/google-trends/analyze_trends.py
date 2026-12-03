#!/opt/hermes/.venv/bin/python3
"""Analyze collected Google Trends data and generate report"""
import json

with open("/opt/data/profiles/work/cron/trends_raw_data.json") as f:
    data = json.load(f)

results = data["results"]

# Extract all rising queries with metadata
all_rising = []
for cat, cat_data in results.items():
    for seed_kw, kw_data in cat_data.items():
        if "rising" in kw_data:
            for r in kw_data["rising"]:
                all_rising.append({
                    "query": r["query"],
                    "value": r["value"],
                    "source_category": cat,
                    "source_seed": seed_kw
                })

# Sort by value descending
all_rising.sort(key=lambda x: x["value"], reverse=True)

print(f"Total rising queries: {len(all_rising)}")
print(f"\n{'='*80}")
print(f"ALL RISING QUERIES (sorted by value)")
print(f"{'='*80}")
for r in all_rising:
    print(f"  {r['value']:>8} | {r['query'][:50]:50s} | [{r['source_category']}] {r['source_seed']}")

# Filter for tool-worthy keywords
exclude_patterns = [
    # Brand names
    "ford", "f-150", "picsart", "shutterfly", "paperless", "fiverr", "canva",
    "davinci", "da vinci", "adobe", "squarespace", "weebly", "bandlab",
    "photopea", "looka", "google slides", "microsoft", "omegle",
    # Pop culture / news
    "lofi girl", "among us", "vtuber", "palworld", "countdown king",
    "zion reed", "dailymotion", "hsr maintenance", "widow maker",
    "the maker perfume", "typer the creator", "typer posey", "jabba counter",
    "voicesfromtheblogs", "brewinghappiness", "stevecheney", "astrodon",
    "myshelf", "asouthernfairytale", "talamis", "melissa and doug",
    "cry at the end of a countdown", "i saw my husband",
    # Over the counter (pharmacy, not counting tool)
    "bactrim", "over the counter",
    # Already massive competitors
    "clideo", "tiktok downloader", "facebook video downloader",
    "instagram photo downloader",
]

def is_tool_worthy(q):
    ql = q.lower()
    # Exclude known patterns
    for pat in exclude_patterns:
        if pat.lower() in ql:
            return False
    # Should have tool potential (contains maker, generator, converter, tracker, editor, tester, etc)
    tool_indicators = [
        "maker", "generator", "converter", "tracker", "editor", "tester",
        "downloader", "translator", "typer", "counter", "calculator",
        "creator", "builder", "tester", "checker", "finder", "planner",
        "resume", "invitation", "logo", "avatar", "photo", "image",
        "video", "font", "emoji", "qr code", "pdf", "habit",
        "air quality", "calorie", "smoke", "wildfire", "hurricane",
        "speed test", "notepad", "markdown", "pig latin"
    ]
    for ind in tool_indicators:
        if ind.lower() in ql:
            return True
    # Specific tool-worthy standalone keywords
    tool_standalone = [
        "font generator", "tier list maker", "notepad online",
        "pdf text editor", "markdown editor", "emoji typer",
        "cursive typer", "pig latin translator",
        "cover letter maker", "minecraft skin maker",
        "stock portfolio tracker", "hurricane tracker",
        "wildfire smoke tracker", "air quality tracker",
        "habit tracker", "smoke tracker", "home run derby tracker",
        "mlb draft signing tracker"
    ]
    return ql in tool_standalone

filtered = [r for r in all_rising if is_tool_worthy(r["query"])]

print(f"\n\n{'='*80}")
print(f"TOOL-WORTHY FILTERED ({len(filtered)} candidates)")
print(f"{'='*80}")
for r in filtered:
    print(f"  {r['value']:>8} | {r['query'][:50]:50s} | [{r['source_category']}] {r['source_seed']}")

# Output as JSON for further processing
with open("/opt/data/profiles/work/cron/filtered_candidates.json", "w") as f:
    json.dump(filtered, f, indent=2, ensure_ascii=False)

print(f"\nFiltered {len(filtered)} tool-worthy candidates out of {len(all_rising)} total rising queries")
