---
name: google-site-analytics
description: "Read live Google Search Console (GSC) and Google Analytics 4 (GA4) reports for authorized sites. Discover domains, GA4 properties, traffic, queries, indexing signals, landing pages, events and conversion trends. Use for 谷歌站点数据、GSC 查询词、GA4 流量获取、全站数据分析 and comparisons with engine PVUV."
---

# Google Site Analytics

Use the bundled Python 3.10+ standard-library client. Run from this skill directory or use its absolute script path. The default profile belongs to one Google login. All commands are read-only for site data. Never print client secrets, tokens, authorization codes or callback URLs in chat.

## Access

1. Run `python3 scripts/analytics.py status`. This tests local setup only. Use `python3 scripts/analytics.py verify` for a live inventory count and one sample report per service. Then try `python3 scripts/analytics.py find example.com example.org` with the requested hosts. Always use a live call to verify access. Do not ask for exports when the credential works.
2. On missing grant or invalid_grant, have the owner run `python3 ~/.agents/skills/google-site-analytics/scripts/connect.py` in their own interactive terminal on this host. Open the Google URL, choose the intended account, grant both read-only scopes, then copy the full loopback URL after consent into that terminal's hidden prompt. An unreachable localhost page is expected. Never send the callback through chat or command arguments. If the skill already issued a fresh link via `analytics.py auth`, use `connect.py --resume` for that link. Starting again invalidates the previous state. The return address must match the OAuth client's registered loopback URI. Avoid using a port serving another application.
3. Keep client.json (Google OAuth web or installed client) and grant.json in ~/.config/google-site-analytics with permissions 600, directory 700. Tokens are independent of Ads. Never substitute other API tokens. Changing users requires explicit new consent, replacing the active profile only on success. A revoked token, expired test grant or changed Google policy may require reauthorization. On SERVICE_DISABLED, enable Search Console API, Analytics Admin API and Analytics Data API in the client project. Report partial service access.
4. Run `python3 scripts/analytics.py list` to discover all accessible verified/unverified sites, GA4 properties and web streams. List refreshes at each invocation. Use --no-streams when only property IDs are needed. For ambiguous domains match measurement IDs and stream hostnames. Never sum overlapping URL-prefix and domain properties or unrelated GA4 properties. Exact host matching does not silently merge subdomains. A hostless app stream requires a property ID.

## Reports

Replace identifiers and dates below with live inventory and requested dates. Add --out NEWFILE.json to save a private, non-overwriting JSON file. Reports are paginated up to --limit (default 1000). Check limitReached, errors and metadata. Use --dims '' for a full-period aggregate. Use --filter dimension=value repeatedly for exact AND filters.

```sh
python3 scripts/analytics.py gsc --site sc-domain:example.com --start 2026-12-10 --end 2026-12-16 --dims date
python3 scripts/analytics.py gsc --site sc-domain:example.com --start 2026-12-10 --end 2026-12-16 --dims query,page,country --filter 'query=example query' --fresh
python3 scripts/analytics.py ga4 --property 123456789 --start 2026-12-10 --end 2026-12-16 --dims date,sessionSourceMedium
python3 scripts/analytics.py ga4 --property 123456789 --start 2026-12-10 --end 2026-12-16 --dims landingPagePlusQueryString --filter 'sessionSourceMedium=google / organic' --metrics sessions,totalUsers,engagedSessions,keyEvents
python3 scripts/analytics.py ga4 --property 123456789 --start 2026-12-10 --end 2026-12-16 --dims eventName --metrics eventCount,totalUsers
```

GSC defaults to final web data in Pacific time. Mark --fresh results provisional. Use query + page + country for attribution. GSC anonymized queries and API limits can leave gaps. GA4 dates use property time zones, respect metadata including thresholding, sampling, currency and data loss. Include hostName where multiple sites share a property. Avoid exposing query strings that could identify users. Distinguish event counts, distinct users, ordered funnels and paid orders. Compare PVUV separately using the engine connector, matching dates and noting time zones. State the last available date and partial days. An empty/unavailable report is not proof of zero. Do not claim index status from impression counts or GA4 receipt from tag presence.
