---
title: 搜词雷达与多源需求挖掘能力总览
created: 2026-12-03
updated: 2026-12-16
category: 独立站与建站 / 找词与需求挖掘 / 搜词雷达
tags: [搜词雷达, 统一找词雷达, 9通道, EasyStarter, GoogleTrends, NewTermRadar, PubSpy]
---

# 搜词雷达与多源需求挖掘能力总览

本目录已完整同步主人当前的 4 套找词/搜词雷达引擎代码（均已脱敏，不含真实 `.env` / `config.json`）：

1. **[`keyword-radar-engine/`](./keyword-radar-engine/)**：主力统一找词雷达与 26 维审核引擎（已升级为 **9 大可插拔通道 × 3 段式漏斗** `system-run`，整合 `channels/`、`emd_checker.py`、`unified_runner.py` 与 115 项单元测试）。
2. **[`new-term-radar-v2/`](./new-term-radar-v2/)**：9 通道 3 段式统一雷达架构文档与 Bot 兼容包装入口 `new_term_radar_v2.py`（全渠道采集+EMD 6 后缀快检 → Google Ads 核量 → SerpAPI+DR 终审 → 通道健康面板同步 Google Sheets）。
3. **[`new-term-radar/`](./new-term-radar/)**：新词爆发雷达 V1（含 Sitemap 监听、Breakout 判定、GSC 回流与多源追踪）。
4. **[`easystarter-and-trends/`](./easystarter-and-trends/)**：EasyStarter 8997+ 词每日增量翻译与汇总脚本 + Google Trends 最稳抓取脚本（`gt_fetch.py`：Cookie 预热 + `/api/explore` + `/widgetdata/relatedsearches`）及 SERP 脚本。
