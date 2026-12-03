---
name: keyword-discovery
description: 独立站找词雷达 Agent（Keyword Discovery）。负责多源新词挖掘、高产站长集群追踪、51词根拓词、对标站出词与粗筛去噪，产出干净候选词池交给审核 Agent（keyword-auditor）。当用户要求“找词、跑找词雷达、扩词根、挖新词、看今天有什么新站词、迭代找词数据源”时使用。
---

# Keyword Discovery Skill（找词 Agent）

本 Skill 专职**“扩大词源 → 去伪粗筛 → 产出干净候选词池”**，与审核 Agent（`keyword-auditor`）完全解耦，可独立迭代，也可通过 `radar-audit` 一键串联。

## 适用工作目录与核心文件

- 工作目录：`/opt/data/home/orca/workspaces/orca-workspace/全自动`
- 词源与种子配置：[seeds.json](file:///opt/data/home/orca/workspaces/orca-workspace/全自动/config/seeds.json)（51 个工具词根、对标 sitemap、商标黑名单）
- 采集器代码：`keyword_radar/collectors/`（`pubspy_watcher.py`、`open_source_collector.py`、`trends_client.py`、`serp_client.py`、`sitemap_watcher.py`、`rdap_client.py`）
- 单元测试：[test_db_and_collectors.py](file:///opt/data/home/orca/workspaces/orca-workspace/全自动/tests/test_db_and_collectors.py)

## 标准执行 SOP（省额度两阶段漏斗）

1. **一键全渠道海选 + 粗筛去噪 + Google Ads 核量 + 自动入 Google Sheet（推荐日常主入口）**：
   ```bash
   # 每次自动跑全源采集 + 博客评论外链池爬虫 + AdSense高产站长集群 + Google Trends 51词根轮询
   # 自动滤掉新闻/开发框架噪音、补齐规划师月搜/美元出价、生成关键词中文与词义简述并写入 AI协作 -> 找词雷达池
   python3 -m keyword_radar.cli discover-all --max-backlink-pages 35 --roots-limit 6 --json
   ```
   也可按需单独跑某个子源：
   ```bash
   python3 -m keyword_radar.cli collect --type all --json          # 含 Steam、Roblox 飙升新游、KnowYourMeme 梗词、Trends RSS、HN、GitHub
   python3 -m keyword_radar.cli backlink-scan --max-pages 35 --probe-top 20 --limit 40 --json  # 博客评论外链池增量爬虫
   python3 -m keyword_radar.cli publishers --recent-days 14 --limit 30 --probe-top 15 --json   # AdSense 高产站长集群
   python3 -m keyword_radar.cli roots --limit-roots 10 --save --json                           # Google Trends 51 词根拓词
   python3 -m keyword_radar.cli combo-loop --top 5 --json
   ```
2. **来源去伪与噪音剔除（必须执行）**：
   - 剔除纯新闻、体育赛事、明星八卦、纯开发框架/基础软件库名。
   - **导航站“最新收录” ≠ 真新站**：对导航站（AIWithMe / AITools.fyi / ToolPilot 等）或 PubSpy 抓来的样本域名，先用免费 `RdapClient` 核对注册年龄；上线超过 6 个月的老站自动剥离出“新词池”，转为“反推其对应的存量品类词”。
   - **裸核心词还原（严禁多拼后缀错失大词）**：对形如 `blurry qr code scanner`、`perceptle game`、`magi 2 ai` 的候选词，自动同步生成裸核心词（`blurry qr code`、`perceptle`、`magi 2`）一起批量进 Google Ads 核量，按量级高的正词口径保留。
3. **Ads 先行批量初筛（严禁没核量就肉眼盲挑 10 个词）**：
   - 先用 **Google Ads REST API 一次批量查完整个候选池的 12 个月逐月搜索量与顶部出价**（1 次请求最多 10,000 词，0 SerpAPI 消耗），按「最新一月量 + 12m 暴涨倍数 + 顶部出价」排序。
   - **严禁用 `gpts` 参照做绝对搜索量乘法估算**（规划师把 `gpts` 并入 `gpt`，换算日搜误差可达百倍）；绝对量只信 Google Ads 官方月搜，11 月新词真空期则明确标为 `真空期` 并交由 Trends 12m + SERP 时间戳复核。
   - 只把 Ads 筛出的 Top 8～12 个高价值词移交 SerpAPI 查真实 SERP，严禁把 SerpAPI 额度浪费在未核量的噪音词上。
4. **一键串联审核 & 自动同步 Google Sheet（`AI协作` → `找词雷达池`）**：
   - `backlink-scan` 默认自动把新冒头站写入 Google Sheet `找词雷达池`（按关键词去重更新，不覆盖历史行）；也可随时手动同步全量发现池：
     ```bash
     python3 -m keyword_radar.cli sheet-sync --limit 100
     ```
   - 选定候选词后直接执行：
     ```bash
     python3 -m keyword_radar.cli radar-audit --collect --limit 8 --mode standard
     # 或针对指定候选词：
     python3 -m keyword_radar.cli radar-audit --keywords "loftia wiki" "roblox thumbnail maker" --mode deep --probe-pricing
     ```

## 如何独立迭代本 Skill

- **新增词源 / 调整采集逻辑**：只修改 `keyword_radar/collectors/` 与 `config/seeds.json`，不要修改 `keyword_radar/analyzers/audit_agent.py`。
- **迭代验收**：
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests/test_db_and_collectors.py -v
  ```
- **安全红线**：绝不将 `config/.env`、`config/google_ads.token`、`config/google_ads_oauth.json` 打印到日志或提交到 Git。
