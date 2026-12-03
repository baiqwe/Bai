# Verified Working Submit Platforms

Probed 316 platforms (DR≥10) on 2026-06-16. 33 had working submit forms (~10% hit rate).

## Consistently Successful (7/7 websites)

| Platform | DR | Submit URL | Status |
|----------|:--:|------------|--------|
| financesonline.com | 87 | /add-product/ | ✅ All 7 sites |
| exactseek.com | 73 | /add.html | ✅ All 7 sites |
| ai-bot.cn | 70 | /add | ✅ All 7 sites (but causes Chromium crash now) |
| futuretools.io | 68 | /submit-a-tool | ✅ All 7 sites |
| tooldirectory.ai | 56 | /submit-tool | ✅ All 7 sites |
| aitooltrek.com | 49 | /submit | ✅ All 7 sites |
| toools.design | 47 | /suggest-a-tool | ✅ All 7 sites |

## Second-Tier Platforms (worked in Week 1, all in dedup)

| Platform | DR | Submit URL | Notes |
|----------|:--:|------------|-------|
| bai.tools | 48 | /submit-ai-tools | ✅ Week 1, now dedup'd |
| ogimage.gallery | 32 | /submit | ✅ Week 1, now dedup'd |
| ainavbar.ai | 29 | /submit | ✅ Week 1, now dedup'd |
| apprater.net | 16 | /add | ✅ Week 1, now dedup'd |
| hacktheprompt.com | 15 | /submit | ✅ Week 1, now dedup'd |
| findtools.ai | 11 | /submit/ | ✅ Week 1, now dedup'd |
| microsaasexamples.com | 38 | /submit | ✅ Week 1, now dedup'd |

## Sometimes Successful (from untried pool — remaining after dedup)

| Platform | DR | Submit URL | Real Status (2026-06-19) |
|----------|:--:|------------|--------------------------|
| dang.ai | 78 | / | ❌ Click timeout |
| activesearchresults.com | 78 | /addwebsite.php | ❌ Response unclear |
| softwaresuggest.com | 78 | /pricing | ❌ Needs paid plan |
| viesearch.com | 73 | /submit | ❌ Click timeout |
| tekpon.com | 72 | /get-listed/ | ❌ Click timeout |
| fivetaco.com | 54 | /submit | ❌ Response unclear |
| footer.design | 50 | /submit | ❌ Click timeout |
| navs.site | 45 | /submit | ❌ Response unclear |
| startuptracker.io | 44 | /submit | ❌ Click timeout |
| theaisurf.com | 35 | /suggest | ❌ Click timeout |
| 9sites.net | 35 | /addurl.php | ❌ Response unclear |
| devpages.io | 33 | /submit-a-tool | ❌ Response unclear |
| saasboilerplates.dev | 33 | /submit/ | ❌ Response unclear |
| webcurate.co | 31 | /submit | ❌ Click timeout |
| aivalley.ai | 31 | /submit | ❌ Click timeout |
| startupspotlight.co | 30 | /submit | ❌ Response unclear |
| startupproject.org | 17 | /submit-startup/ | ❌ Response unclear |
| startupcollections.com | 17 | /collection/... | ❌ Click timeout |
| **joinly.xyz** | **11** | **/submit-startup** | **✅ Still working (only one)** |

## Current Verdict (2026-06-19)

Only **1 platform** in the untried pool consistently works:
- **joinly.xyz** (DR:11) — the sole remaining productive submission channel

All other remaining platforms exhibit one of these failure modes:
- **Click timeout** — Submit button hidden behind overlays/modals
- **Response unclear** — Form submits but no success confirmation text
- **Needs paid plan** — Requires subscription to submit

For sustained performance, the system needs new platforms added to `working_platforms.json`, or the multi-path probing fix (trying `/submit`, `/add`, `/suggest` etc. on each platform) to be implemented.

