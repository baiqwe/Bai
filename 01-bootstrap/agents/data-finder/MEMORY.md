# Memory

One line per fact, newest first. Longer notes go in memory/<topic>.md.
- 2026-12-02 Connected Google Sheets OAuth (token stored in `config/google_sheets_token.json`, auto-refreshes); target spreadsheet is `AI协作` (`<GOOGLE_SHEET_ID>`) with tabs `外链目录池`, `博客评论外链源`, `近7天活跃站(94)`, `每日新增站点`, synced via `scripts/sync_google_sheet.py`.
- 2026-12-02 Built persistent master backlink/directory pool at `data/master_directory_pool.csv` (605 unique directories, 258 AI/tool-focused, merged from `github.com/ViggoZ/Startup-Launch-Directory` / `aimaker.dev/directory` + existing AI directories); use this pool alongside the Excel blog-comment pool when discovering newly launched sites.
- 2026-12-01 Installed Scrapling v0.5.2 (`uv tool install "scrapling[ai]"`), official skill in `skills/scrapling-official/`, and Orca MCP server `scrapling`; Chromium browsers are in `/opt/data/home/.cache/ms-playwright` (pass `PLAYWRIGHT_BROWSERS_PATH=/opt/data/home/.cache/ms-playwright` for CLI browser fetches; MCP already sets it).
