# Memory

One line per fact, newest first. Longer notes go in memory/<topic>.md.

- 2026-12-03: 已将整套初始化与 LLM-Wiki 去重沉淀能力封装为可迁移 Skill `bai-knowledge-curator`（位于本机 `skills/bai-knowledge-curator/` 及仓库 `01-bootstrap/skills/bai-knowledge-curator/`），含 `wiki_dedup_check.py` 与 `sanitize_check.py`；新 Agent 拿到 `https://github.com/baiqwe/Bai` 即可自动继承并启用。
- 2026-12-03: `03-site-building/` 已重构为 6 大阶段 × 15 个精细子目录，并完整脱敏同步了搜词雷达（`keyword_radar`、`new-term-radar`、`easystarter`、`gt_fetch`）、`keyword-lab`、605+ 外链目录池、Cubox 外链合集、Playwright 外链脚本、303站 Sitemap 监控爬虫、Scrapling 架构与 Google Sheets 同步脚本。
- 2026-12-03: 引入 LLM-Wiki 模式（`WIKI_INDEX.md` + `wiki_dedup_check.py`）：每次新内容入库先过价值准入与查重闸门（`SKIP` / `MERGE` / `CREATE` / `TRIAGE`），拒绝重复累加。
- 2026-12-03: 主人已授权直接脱敏提交并推送新沉淀资产到 `git@github.com:baiqwe/Bai.git`（本地仓库 `/opt/data/home/.orca/bots/bot-2/bai-repo`）；采用“会话按需 + 跨 Bot 投递”模式，不做本地文件监控与全盘定时同步。
- 2026-12-03: 拿不准分类的内容先入 `99-inbox-triage/` 并在 `PENDING.md` 登记编号（`T001` 等）与候选分类，由带 precheck 的定时提醒（周一/周四 10:00 UTC+8）在有待处理条目时通知主人拍板。
- 2026-12-03: 跨 Bot 投递协议已写入 `~/.gemini/config/GEMINI.md` 并同步通知 `Hermes` 与 `找数据`。
