---
title: 新词监控雷达 V2（病毒特效 + 大模型 Day-0 + 外链池 + EMD 抢注快检）
created: 2026-12-14
updated: 2026-12-14
last_verified: 2026-12-14
category: 独立站与建站 / 找词与需求挖掘 / 搜词雷达
tags: [新词雷达V2, MakeViral, Day0情报, EMD抢注快检, 博客外链池, 决策引擎]
cross_refs:
  - 03-site-building/01-keyword-discovery/radar-and-sources/README.md
  - 02-ai-craft/skills/site-and-seo/new-term-radar-v2/SKILL.md
  - 03-site-building/02-site-planning-and-architecture/domains-and-rdap/rdap-domain-strategy.md
  - 03-site-building/06-infrastructure-and-scraping/scraping-and-crawlers/scrapling-and-crawler-architecture.md
source: 找数据 Bot（new-term-radar-v2 Skill + scripts/new_term_radar_v2.py）
---

# 新词监控雷达 V2（`new-term-radar-v2`）

> 融合 `GoSailGlobal/new-term-radar` 决策引擎与三大高敏信号通道（病毒视频特效 + 大模型 Day-0 + 活跃博客评论外链池），自动做 6 后缀 EMD 域名抢注快检、首日建档 + 第 3 天复读，输出三档建站决策并同步 Google Sheets。

## 一、三大监控通道
1. **A-Day0 大模型情报通道**：TestingCatalog RSS（泄露/盲测/构建拆包）、`fal.ai` 公共模型目录、`OpenRouter` 新上架模型。
2. **B-病毒特效热词通道**：`MakeViral.ai` 首页热门榜与 `/templates` 趋势模板（捕捉 TikTok/Reels 爆款特效词）、`KnowYourMeme` Trending（遇反爬记 WARN 不中断流水线）。
3. **C-外链评论池差集通道**：扫描活跃博客评论页近 3 天新增留链，捕获同行刚建站立刻铺链的新词。

## 二、决策引擎规则与信号标记
- **同表双展**：新词 + 对应通用需求词同表展开，逐条保留来源原文与证据链接。
- **模态优先级**：`🎬 视频 > 🎙 语音/音频 > 🖼 图像 > 🎮 游戏/测试 > 🛠 实用工具 > 📝 文本`。
- **关键信号标记**：
  - `⚠`：含品牌/IP 词（保留提示，由站长自行评估商标/版权风险）；
  - `⚡`：来源原文提及手工剪辑 / CapCut / Alight Motion / 手动 Prompt 流程，标识**「一键网页工具」蓝海缺口**。
- **6 后缀 EMD 抢注快检**：对 Top 40 候选词自动探测 `.com / .ai / .app / .video / .org / .me` 的 DNS 解析与 RDAP 注册时间，量化抢注拥挤度。
- **持久化复读与分级输出**：首日建档 + 第 3 天复读（`state.json`），输出 `优先`（高热度且 EMD `<=3`）/ `观察 ↓`（高热度但 EMD `>=4` 显拥挤）/ `观察` / `跳过`，同步写入协作表格 **`新词雷达-决策表`**。

## 三、已同步资产与运行方式
- **源码**：[`new_term_radar_v2.py`](./new_term_radar_v2.py)（依赖本地 Scrapling Python 环境与脱敏后的 `sync_google_sheet.py`）
- **配套 Skill**：[`02-ai-craft/skills/site-and-seo/new-term-radar-v2/SKILL.md`](../../../../02-ai-craft/skills/site-and-seo/new-term-radar-v2/SKILL.md)

```bash
# 完整跑通三通道 + EMD 抢注快检 + 同步 Google Sheets
python3 new_term_radar_v2.py

# 仅产出本地 Markdown/CSV，不同步表格
python3 new_term_radar_v2.py --no-sync

# 跳过博客评论池（约 8 秒快速跑通道 A+B + EMD 快检）
python3 new_term_radar_v2.py --skip-blogs
```
