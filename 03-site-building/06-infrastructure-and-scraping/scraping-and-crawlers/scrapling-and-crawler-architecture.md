---
title: 爬虫与全网数据采集能力架构（Scrapling / Playwright / Sitemap 监控）
created: 2026-12-03
updated: 2026-12-03
category: 独立站与建站 / 基础设施与爬虫 / 爬虫架构
tags: [Scrapling, Playwright, Sitemap监控, 爬虫, browser-act]
---

# 爬虫与全网数据采集能力架构

本目录沉淀了主人当前用于竞品监控、外链挖掘、关键词采集和全网抓取的完整爬虫能力矩阵：

## 1. Scrapling 隐身抓取主力（`找数据` Bot + MCP + CLI）
- **安装方式**：`uv tool install "scrapling[ai]"`（当前实测版本 `v0.5.2`）。
- **核心能力**：静态 HTTP 请求、Stealth Playwright 动态浏览器渲染、交互动作、网络请求捕获与元素精准提取。
- **最佳实践红线**：
  - 使用 Scrapling CLI 时**始终加 `--ai-targeted` 参数**，自动过滤广告与潜在提示词注入；
  - CLI 走浏览器抓取时需传入环境变量 `PLAYWRIGHT_BROWSERS_PATH=<LOCAL_PLAYWRIGHT_BROWSERS_PATH>`（MCP Server 已内置该配置）。
- **配套资产**：Skill [`scrapling-official`](../../../02-ai-craft/skills/research-and-scraping/scrapling-official/) + MCP [`02-ai-craft/mcp/README.md`](../../../02-ai-craft/mcp/README.md)。

## 2. 浏览器自动化补充：`browser-act`
- 适用于需保持登录态、点击表单工作流、截图验收、HAR/XHR 抓取的场景；见 Skill [`browser-act`](../../../02-ai-craft/skills/research-and-scraping/browser-act/)。

## 3. 303 站 Sitemap 统一监控爬虫（已同步源码）
- 源码路径：[`sitemap-monitor/`](./sitemap-monitor/)（`monitor.py`、`extract_sites.py`、`sites.json`）。
- 机制：对 303 个竞品/高产站长站点做 Sitemap 哈希快照比对，第一时间发现新上线页面与新工具词。

## 4. Google Sheets 协作同步脚本（已同步脱敏源码）
- 源码路径：[`google-sheets-sync/sync_google_sheet.py`](./google-sheets-sync/sync_google_sheet.py)（将外链目录池、近 7 天活跃站、每日新增站点同步至协作表格，凭证路径与表 ID 已脱敏）。
