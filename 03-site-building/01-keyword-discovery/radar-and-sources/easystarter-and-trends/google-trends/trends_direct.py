#!/usr/bin/env python3
"""Google Trends scraper - direct HTTP requests approach."""

import json
import sys
import re
import time
import random
import requests

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

def get_trends_data(seed_keyword, geo='US'):
    """Get related queries using the Google Trends widget API."""
    session = requests.Session()
    session.headers.update({
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'en-US,en;q=0.9',
        'Referer': 'https://trends.google.com/',
    })
    
    # Step 1: Get initial token/cookies from trends homepage
    try:
        r = session.get('https://trends.google.com/trends/', timeout=15)
        r.raise_for_status()
    except Exception as e:
        return {"seed": seed_keyword, "error": f"Homepage failed: {e}", "rising": [], "top": []}
    
    # Step 2: Build the explore request
    # The widget API uses a token obtained from /trends/api/explore
    params = {
        'hl': 'en-US',
        'tz': '360',
        'req': json.dumps({
            'comparisonItem': [{
                'keyword': seed_keyword,
                'geo': geo,
                'time': 'today 7-d'
            }],
            'category': 0,
            'property': ''
        })
    }
    
    try:
        r = session.get(
            'https://trends.google.com/trends/api/explore',
            params=params,
            timeout=15
        )
        r.raise_for_status()
    except Exception as e:
        return {"seed": seed_keyword, "error": f"Explore failed: {e}", "rising": [], "top": []}
    
    # Response format: ")]}',\n{...}"
    text = r.text
    if text.startswith(")]}',\n"):
        text = text[5:].strip()
    
    try:
        explore_data = json.loads(text)
    except json.JSONDecodeError as e:
        return {"seed": seed_keyword, "error": f"JSON parse failed: {e}", "raw_preview": text[:500], "rising": [], "top": []}
    
    # Step 3: Find the related queries widget
    widgets = explore_data.get('widgets', [])
    
    related_widget = None
    for w in widgets:
        if w.get('id') == 'RELATED_QUERIES':
            related_widget = w
            break
    
    if not related_widget:
        return {"seed": seed_keyword, "error": "No RELATED_QUERIES widget found", "rising": [], "top": []}
    
    # Step 4: Get the related queries data
    token = related_widget.get('token')
    req_data = related_widget.get('request', {})
    
    params = {
        'hl': 'en-US',
        'tz': '360',
        'req': json.dumps(req_data),
        'token': token,
    }
    
    try:
        r = session.get(
            'https://trends.google.com/trends/api/widgetdata/relatedsearches',
            params=params,
            timeout=15
        )
        r.raise_for_status()
    except Exception as e:
        return {"seed": seed_keyword, "error": f"Related searches failed: {e}", "rising": [], "top": []}
    
    text = r.text
    if text.startswith(")]}',\n"):
        text = text[5:].strip()
    
    try:
        related_data = json.loads(text)
    except json.JSONDecodeError as e:
        return {"seed": seed_keyword, "error": f"Related JSON parse failed: {e}", "rising": [], "top": []}
    
    # Parse rising and top queries
    rising_list = []
    top_list = []
    
    # The related_data has a rankedList with rankedKeyword items
    ranked_list = related_data.get('rankedList', [])
    for ranked in ranked_list:
        rank_type = ranked.get('rankedKeyword', [])
        for item in rank_type:
            query = item.get('query', '')
            value = item.get('value', '')
            # Determine if rising or top
            # Rising items have value like "Breakout" or "+X%"
            if value and isinstance(value, str) and ('%' in value or 'Breakout' in value):
                rising_list.append({"query": query, "value": value})
            else:
                top_list.append({"query": query, "value": value})
    
    return {
        "seed": seed_keyword,
        "error": None,
        "rising": rising_list,
        "top": top_list[:20]
    }


if __name__ == "__main__":
    seed = sys.argv[1] if len(sys.argv) > 1 else "calculator"
    geo = sys.argv[2] if len(sys.argv) > 2 else "US"
    result = get_trends_data(seed, geo)
    print(json.dumps(result, ensure_ascii=False, indent=2))
