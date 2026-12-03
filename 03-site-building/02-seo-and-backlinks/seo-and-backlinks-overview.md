# SEO, Tool Sites & Keyword Infrastructure

- **Sites**: Owner runs 7 websites (including `animeify.co`) and builds SEO tool sites (出海工具站) from keyword/trend research.
- **Keyword/Trend Analysis Output Preference**:
  1. Ranked priority table directly in chat.
  2. Full translated dataset attached as an Excel file.
  3. Explicit "what NOT to build" avoid-list.
- **Backlink Automation (legacy Hermes `wl` profile)**:
  - Playwright/Chromium at `/opt/data/playwright-browsers/`, ~884 platforms, runs 8-12h.
  - Scripts: `backlink_start.sh` (setsid background, `run.lock`) and `backlink_deliver.sh` (19:00 / 05:30 UTC, `.last_delivered`). Daily 06:00 UTC via `wl` profile.
- **Keyword Infrastructure (legacy Hermes `work` profile)**:
  1. Unified sitemap monitor: `/opt/data/sitemap_monitor/unified` (303 sites, `monitor.py`, hash snapshots, `work` 01:30; old `dev`/`personal`/`work-v4` paused).
  2. EasyStarter trends: `/opt/data/easystarter_trends` (8,997 terms, `daily_easystarter.py`, 600/day, `work` 03:00).
  3. New-term radar: `/opt/data/new-term-radar` (missing `AISA_API_KEY`).
  4. Google Trends fetcher: `profiles/work/cron/gt_fetch.py` (cookie warmup + `/api/explore` + `/widgetdata/relatedsearches`).
- **V2EX**: username `<V2EX_USERNAME>`; referenced by `seo-growth-pipeline`.
