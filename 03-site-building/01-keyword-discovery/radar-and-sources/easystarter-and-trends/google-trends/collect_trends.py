#!/opt/hermes/.venv/bin/python3
"""
Google Trends Rising Queries Collector
Collects related rising queries for tool-category seed keywords.
"""
from pytrends.request import TrendReq
import json
import time
import random

# Seed keywords organized by category
SEED_KEYWORDS = {
    "计算器类": [
        "calculator", "mortgage calculator", "bmi calculator", 
        "salary calculator", "tax calculator", "tip calculator",
        "calculator online", "calculator free"
    ],
    "生成器类": [
        "generator", "name generator", "password generator", 
        "meme generator", "qr code generator", "ai generator",
        "image generator", "story generator"
    ],
    "转换器类": [
        "converter", "pdf converter", "mp3 converter", 
        "image converter", "unit converter", "currency converter",
        "video converter"
    ],
    "创建/制作类": [
        "maker", "logo maker", "avatar maker", 
        "resume maker", "invitation maker", "video maker",
        "website maker"
    ],
    "追踪/检测类": [
        "tracker", "calorie tracker", "habit tracker", 
        "ip tracker", "website tracker", "keyword tracker"
    ],
    "编辑器类": [
        "editor", "photo editor", "video editor", 
        "image editor", "pdf editor", "text editor"
    ],
    "其他工具类": [
        "tester", "speed test", "counter", 
        "countdown", "typer", "translator", "downloader"
    ]
}

pytrends = TrendReq(hl='en-US', tz=360, timeout=(10, 25), retries=2, backoff_factor=0.1)

all_results = {}

for category, keywords in SEED_KEYWORDS.items():
    category_results = {}
    for kw in keywords:
        print(f"\n{'='*60}")
        print(f"[{category}] Fetching: {kw}")
        print(f"{'='*60}")
        try:
            # Build payload
            pytrends.build_payload([kw], cat=0, timeframe='now 7-d', geo='US')
            time.sleep(2)  # Rate limiting
            
            # Get related queries
            related = pytrends.related_queries()
            
            if kw in related and related[kw] is not None:
                rising = related[kw]['rising']
                top = related[kw]['top']
                
                result = {}
                
                if rising is not None and not rising.empty:
                    rising_list = []
                    for _, row in rising.iterrows():
                        rising_list.append({
                            "query": row.get('query', ''),
                            "value": row.get('value', '')
                        })
                    result['rising'] = rising_list
                    print(f"  Rising queries: {len(rising_list)}")
                    for r in rising_list[:10]:
                        print(f"    ↑ {r['query']} ({r['value']})")
                else:
                    result['rising'] = []
                    print("  No rising queries")
                
                if top is not None and not top.empty:
                    top_list = []
                    for _, row in top.iterrows():
                        top_list.append({
                            "query": row.get('query', ''),
                            "value": row.get('value', '')
                        })
                    result['top'] = top_list[:10]  # Just first 10 top queries for reference
                else:
                    result['top'] = []
                
                category_results[kw] = result
            else:
                print(f"  No related queries returned")
                category_results[kw] = {"rising": [], "top": []}
                
        except Exception as e:
            print(f"  ERROR: {e}")
            category_results[kw] = {"rising": [], "top": [], "error": str(e)}
        
        # Random jitter to avoid rate limiting
        time.sleep(random.uniform(1, 3))
    
    all_results[category] = category_results

# Save results
output = {
    "seed_keywords": SEED_KEYWORDS,
    "results": all_results
}

with open("/opt/data/profiles/work/cron/trends_raw_data.json", "w") as f:
    json.dump(output, f, indent=2, ensure_ascii=False)

print("\n\n" + "="*60)
print("DONE! Data saved to trends_raw_data.json")
print("="*60)

# Summary
total_rising = 0
for cat, cat_results in all_results.items():
    for kw, data in cat_results.items():
        if 'rising' in data:
            total_rising += len(data['rising'])

print(f"\nTotal rising queries collected: {total_rising}")
