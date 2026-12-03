#!/usr/bin/env python3
"""Google Trends scraper with aggressive backoff - single keyword per run."""

import json
import sys
import time
import random
from pytrends.request import TrendReq

def get_rising(seed, geo='US'):
    """Single keyword, with retry."""
    ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    
    for attempt in range(3):
        try:
            pytrends = TrendReq(
                hl='en-US', tz=360, timeout=(20, 40),
                requests_args={'headers': {'User-Agent': ua}}
            )
            # Use past 90 days instead of 7-d to avoid rate limiting
            pytrends.build_payload(kw_list=[seed], timeframe='now 90-d', geo=geo)
            related = pytrends.related_queries()
            
            if seed not in related or related[seed] is None:
                return {"seed": seed, "rising": [], "top": [], "error": None}
            
            rising_data = []
            rising = related[seed].get('rising')
            if rising is not None and not rising.empty:
                for _, row in rising.iterrows():
                    rising_data.append({
                        "query": row.get("query", ""),
                        "value": row.get("value", "")
                    })
            
            top_data = []
            top = related[seed].get('top')
            if top is not None and not top.empty:
                for _, row in top.iterrows():
                    top_data.append({
                        "query": row.get("query", ""),
                        "value": row.get("value", "")
                    })
            
            return {"seed": seed, "rising": rising_data, "top": top_data, "error": None}
            
        except Exception as e:
            err = str(e)
            if "429" in err:
                wait = (3 ** attempt) * 10 + random.uniform(1, 5)
                time.sleep(wait)
                continue
            return {"seed": seed, "rising": [], "top": [], "error": err}
    
    return {"seed": seed, "rising": [], "top": [], "error": "Max retries (429)"}

if __name__ == "__main__":
    seed = sys.argv[1] if len(sys.argv) > 1 else "calculator"
    geo = sys.argv[2] if len(sys.argv) > 2 else "US"
    result = get_rising(seed, geo)
    print(json.dumps(result, ensure_ascii=False, indent=2))
