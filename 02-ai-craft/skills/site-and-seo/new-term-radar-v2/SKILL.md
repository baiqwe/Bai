---
name: new-term-radar-v2
description: 全渠道统一找词雷达 V2（9 大可插拔通道采集 → 粗筛+EMD 6后缀快检 → Google Ads 批量核量 → SerpAPI+Ahrefs DR 终审 → 多明细日报与 Google Sheets 同步）。
---

# 新词监控雷达 V2 (`new-term-radar-v2`)

## 用途

通过统一引擎 `keyword_radar.cli system-run`（或兼容包装脚本 `scripts/new_term_radar_v2.py`），执行「全渠道采集 → 粗筛+EMD快检 → Google Ads批量核量 → 精选高价值词SerpAPI+DR终审」三段式漏斗，输出分渠道明细、Ads核量明细、SERP终审明细与通道健康面板，并同步到 Google Sheet **`AI协作`**。

### 覆盖 9 大可插拔通道（支持 `--channels` / `--skip-channels` 单独调试）
1. **`ai_day0`**：TestingCatalog RSS + `fal.ai` 公共模型目录 + `OpenRouter` 新模型 + Hugging Face Trending + 本地 AI 情报归档。
2. **`viral_effects`**：`MakeViral.ai` 热门模板/榜单（已修复积分/文案噪声切词）+ `KnowYourMeme` Trending（Google News RSS 绕过 403）。
3. **`backlink_pool`**：合并完整 108+ 活跃博客评论外链池，并发抽取近 N 天新增留链 + 首页 `title/H1` + RDAP 域龄去伪。
4. **`directory_pool`**：基于 `data/master_directory_pool.csv` 巡检可无拦截抓取的高质量 AI/工具目录近期上架词。
5. **`pubspy_publishers`**：PubSpy 近期新站 + AdSense 高产站长集群顺藤摸瓜。
6. **`new_site_radar`**：New Site Radar (`newsiteradar.app`) 合规采集（严格遵守 `robots.txt`、禁止 `/api/`、低频限速与 `429` 降级、`site-data` JSON 严格校验）。
7. **`open_communities`**：Roblox 飙升新游 + Steam 热销/新品 + Hacker News (`Show HN` & `Ask HN` 痛点) + GitHub Trending & Recent AI。
8. **`trends_roots`**：Google Trends US 每日热搜 RSS + 51 工具词根轮询上升词 + Google/YouTube 联想矩阵。
9. **`competitor_sitemaps`**：竞品可用 Sitemap（Poki/CrazyGames/CoolMathGames/Toolify/TinyWow/Beebom）增量监控 + 同行内页套娃反推。

## 运行方式

```sh
# 方式 1：统一 CLI（推荐）
python3 -m keyword_radar.cli system-run --env /opt/data/home/orca/workspaces/orca-workspace/全自动/config/.env --serp-top 5

# 方式 2：Bot 兼容包装脚本
python3 scripts/new_term_radar_v2.py
python3 scripts/new_term_radar_v2.py --no-sync --skip-blogs
```
