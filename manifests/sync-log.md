# 资产沉淀与同步日志

## 2026-12-03 — Codex 规则归档
- `[CREATE]` `01-bootstrap/rules/website-change-rules.md`：归档存量保护与网站改动审批规范，补充首页导航及索引。

## 2026-12-03 — v2 架构升级：[CREATE/UPGRADE] 可迁移 Skill + 建站 6 阶段细分 + 爬虫/雷达同步 + LLM-Wiki 引擎
- `[CREATE]` 封装可迁移核心 Skill `bai-knowledge-curator`（`01-bootstrap/skills/bai-knowledge-curator/` 及 `02-ai-craft/skills/agents-and-ops/bai-knowledge-curator/`），内置 `wiki_dedup_check.py` 与 `sanitize_check.py`，并在 `README.md` 提供给任意新 Agent 的一键启动指令。
- `[UPGRADE]` 将 `03-site-building/` 从 4 个粗目录重构为 **6 大阶段 × 15 个精细子目录**（找词挖掘 / 立项域名 / 建站前端 / SEO与外链 / 运营变现 / 爬虫与运维）。
- `[CREATE]` 完整脱敏同步爬虫与搜词雷达核心代码：`keyword_radar`、`new-term-radar`、`easystarter`、`gt_fetch`/Trends、303站 `sitemap-monitor`、`keyword-lab`、605+ `master_directory_pool.csv`、Cubox 外链合集、Playwright 自动外链脚本、`sync_google_sheet.py`。
- `[CREATE]` 建立 `WIKI_INDEX.md`（45 篇权威页）与 LLM-Wiki 5 步入库闸门（价值准入 + 查重 `SKIP/MERGE/CREATE/TRIAGE`，杜绝重复累加）。

## 2026-12-03 — v1 首次全量建库
- 初始化 8 大一级目录、34 个 Skills、2 个 MCP 脱敏模板、3 个 Agent 快照、待确定区与示范归档 UI 指南。
