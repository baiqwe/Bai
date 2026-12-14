---
title: 搜词雷达与多源需求挖掘能力总览
created: 2026-12-03
updated: 2026-12-14
category: 独立站与建站 / 找词与需求挖掘 / 搜词雷达
tags: [搜词雷达, EasyStarter, GoogleTrends, NewTermRadar, NewTermRadarV2, PubSpy]
---

# 搜词雷达与多源需求挖掘能力总览

本目录已完整同步主人当前的 4 套找词/搜词雷达引擎代码（均已脱敏，不含真实 `.env` / `config.json`）：

1. **[`keyword-radar-engine/`](./keyword-radar-engine/)**：主力双 Agent 找词雷达与 26 维审核引擎（含 PubSpy 新站监控、多源免费挖词、SERP/RDAP/Trends/Ahrefs DR/Google Ads 采集器、外链评论雷达与 GeFeiSites 桥接）。
2. **[`new-term-radar/`](./new-term-radar/)**：新词爆发雷达 V1（含 Sitemap 监听、Breakout 判定、GSC 回流与多源追踪）。
3. **[`new-term-radar-v2/`](./new-term-radar-v2/)**：新词监控雷达 V2（融合病毒视频特效 MakeViral.ai + 大模型 Day-0 情报 TestingCatalog/fal.ai/OpenRouter + 活跃博客评论外链池差集 + 6 后缀 EMD 抢注快检 + 首日/第 3 天复读决策，同步 Google Sheets）。
4. **[`easystarter-and-trends/`](./easystarter-and-trends/)**：EasyStarter 8997+ 词每日增量翻译与汇总脚本 + Google Trends 最稳抓取脚本（`gt_fetch.py`：Cookie 预热 + `/api/explore` + `/widgetdata/relatedsearches`）及 SERP 脚本。
