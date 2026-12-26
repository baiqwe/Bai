---
title: 9 通道 3 段式统一找词雷达系统（New-Term-Radar V2 / system-run）
created: 2026-12-14
updated: 2026-12-16
last_verified: 2026-12-16
category: 独立站与建站 / 找词与需求挖掘 / 搜词雷达
tags: [统一找词雷达, 9通道, 三段式漏斗, EMD快检, GoogleAds核量, SerpAPI终审]
cross_refs:
  - 03-site-building/01-keyword-discovery/radar-and-sources/README.md
  - 03-site-building/01-keyword-discovery/radar-and-sources/keyword-radar-engine/README.md
  - 02-ai-craft/skills/site-and-seo/new-term-radar-v2/SKILL.md
  - 03-site-building/02-site-planning-and-architecture/domains-and-rdap/rdap-domain-strategy.md
source: 找数据 Bot（工作项 #19，unified-keyword-radar 分支 mrwhite/unified-keyword-radar，115 项单测 + 真实 E2E 验证）
---

# 9 通道 3 段式统一找词雷达系统（`system-run` / `new-term-radar-v2`）

> 已于 2026-12-16 升级为**可插拔 9 通道 × 3 段式漏斗**统一引擎（核心模块合并进 [`keyword-radar-engine/`](../keyword-radar-engine/)：`keyword_radar/channels/`、`emd_checker.py`、`unified_runner.py`、`cli.py system-run`），`new_term_radar_v2.py` 保留为 Bot 兼容包装入口，已通过 115 项单元测试与真实 E2E 验证。

## 一、三段式漏斗架构
1. **第一段｜全渠道采集 + 中文词义 + 粗筛与 6 后缀 EMD 快检**：9 大独立通道并发采集、去噪、还原词义，对候选词执行 `.com/.ai/.app/.video/.org/.me` DNS+RDAP 抢注快检。
2. **第二段｜Google Ads 批量核量明细**：批量回查 12 个月趋势、月均/最新月搜索量、增长率、爆发倍数、顶部出价与高敏真空期标记，按综合分排序。
3. **第三段｜SerpAPI + Ahrefs DR 终审明细 + 通道迭代面板**：对 Top 高分候选词实查首页分布、最弱占位者 DR、可争席位与核心功能缺口，输出建站结论，并生成《通道能力持续迭代面板》（耗时/原始/去噪/保留/Ads有量/入选SERP/告警）同步至 Google Sheet **`AI协作`**。

## 二、9 大可插拔通道（支持 `--channels` / `--skip-channels` 单独调试）
| 编号 | 通道 ID | 数据源与核心能力 |
|---|---|---|
| A | `ai_day0` | TestingCatalog RSS + `fal.ai` 公共模型目录 + `OpenRouter` 新模型 + Hugging Face Trending + 本地 AI 情报归档 |
| B | `viral_effects` | `MakeViral.ai` 热门模板/榜单（已修积分/文案噪声切词）+ `KnowYourMeme` Trending（Google News RSS 绕 403） |
| C | `backlink_pool` | 合并 108+ 活跃博客评论外链池，并发抽取近 N 天新增留链 + 首页 `title/H1` + RDAP 域龄去伪 |
| D | `directory_pool` | 基于 605+ `master_directory_pool.csv` 巡检高质量 AI/工具目录近期上架词 |
| E | `pubspy_publishers` | PubSpy 近期新站 + AdSense 高产站长集群顺藤摸瓜 |
| F | `new_site_radar` | New Site Radar (`newsiteradar.app`) 合规采集（遵守 `robots.txt`、禁 `/api/`、低频限速与 `429` 降级、`site-data` JSON 校验） |
| G | `open_communities` | Roblox 飙升新游 + Steam 热销/新品 + Hacker News (`Show HN` / `Ask HN` 痛点) + GitHub Trending & Recent AI |
| H | `trends_roots` | Google Trends US 每日热搜 RSS + 51 工具词根轮询上升词 + Google/YouTube 联想矩阵 |
| I | `competitor_sitemaps` | 竞品可用 Sitemap（Poki/CrazyGames/CoolMathGames/Toolify/TinyWow/Beebom）增量监控 + 同行内页套娃反推 |

## 三、运行方式与已同步代码
- **统一引擎核心**：[`../keyword-radar-engine/keyword_radar/`](../keyword-radar-engine/keyword_radar/)（含 `channels/`、`emd_checker.py`、`unified_runner.py`、`cli.py`）
- **Bot 兼容入口**：[`new_term_radar_v2.py`](./new_term_radar_v2.py)
- **配套 Skill**：[`02-ai-craft/skills/site-and-seo/new-term-radar-v2/SKILL.md`](../../../../02-ai-craft/skills/site-and-seo/new-term-radar-v2/SKILL.md)

```bash
# 方式 1：统一 CLI（推荐）
python3 -m keyword_radar.cli system-run --env <path/to/config/.env> --serp-top 5

# 方式 2：Bot 兼容包装脚本
python3 new_term_radar_v2.py
python3 new_term_radar_v2.py --no-sync --skip-blogs
```
