---
name: new-term-radar-v2
description: 全赛道新词监控雷达 V2（融合病毒视频特效热词 MakeViral.ai、大模型 Day-0 情报 TestingCatalog/fal.ai/OpenRouter、活跃博客评论外链池差集与 GoSailGlobal/new-term-radar 决策引擎），自动做 EMD 域名抢注快检并同步到 Google Sheet AI协作「新词雷达-决策表」。
---

# 新词监控雷达 V2 (`new-term-radar-v2`)

## 用途

运行 `scripts/new_term_radar_v2.py`，每日自动扫描三大高敏新词通道，产出按 UTC 日期命名的中文决策日报 Markdown 和 CSV，并同步到 Google Sheet **`AI协作`** 的独立工作表 **`新词雷达-决策表`**（不触碰其他标签页）。

### 覆盖通道
1. **A-Day0 情报通道**：TestingCatalog RSS（泄露/盲测/构建拆包）、`fal.ai` 公共模型目录、`OpenRouter` 新上架模型。
2. **B-病毒特效热词通道**：`MakeViral.ai` 首页热门榜与 `/templates` 趋势模板（捕捉 `headbop`、`hotel lobby`、`burning bridges`、`Bulin 47` 等 TikTok/Reels 爆款特效词）、`KnowYourMeme` Trending（如遇拦截记 WARN 不中断）。
3. **C-外链评论池通道**：扫描 `data/active_blog_comment_urls.json` 中活跃博客评论页近 3 天新增留链，发现刚建站立刻铺链的新词。

### 决策引擎规则（参考 `zhuyansen/new-term-radar`）
- **新词 + 对应通用需求词同表展开**，每条保留来源原文与链接作依据。
- **模态优先级**：`🎬 视频 > 🎙 语音/音频 > 🖼 图像 > 🎮 游戏/测试 > 🛠 实用工具 > 📝 文本`。
- **关键标记**：
  - `⚠`：含品牌/IP 词（保留但由站长自行判断商标/版权风险）。
  - `⚡`：来源原文提及手工剪辑/CapCut/Alight Motion/Prompt 流程，存在“一键网页工具”蓝海缺口。
- **EMD 域名抢注快检**：对 Top 40 候选词自动探测 `.com/.ai/.app/.video/.org/.me` 的 DNS 解析与 RDAP 注册时间，量化抢注拥挤度。
- **首日建档 + 第 3 天复读**：状态持久化在 `data/new_term_radar_v2/state.json`。
- **三档决策**：`优先`（高热度且 EMD ≤3）、`观察 ↓`（高热度但 EMD ≥4 已显拥挤）、`观察`、`跳过`。

## 运行方式

在 bot home 目录下使用 Scrapling Python 环境执行：

```sh
/opt/data/home/.local/share/uv/tools/scrapling/bin/python scripts/new_term_radar_v2.py
```

可选参数：
- `--no-sync`：只生成本地 `reports/new_term_radar_v2/radar_v2_<日期>.md` 与 `.csv`，不同步 Google Sheets。
- `--skip-blogs`：跳过博客评论池扫描（约 8 秒快速跑完通道 A+B 与 EMD 快检）。
