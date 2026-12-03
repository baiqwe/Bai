# Keyword Radar & Audit Skills (`keyword-discovery` + `keyword-auditor`)

独立站自动化「找词雷达 + 26 维建站可行性审核」双 Agent Skill 与 CLI 引擎。支持两个 Skill 独立迭代，也支持一条命令串联跑通。

## 目录结构

- **两个独立 Agent Skill**：
  - [`.agents/skills/keyword-discovery/SKILL.md`](.agents/skills/keyword-discovery/SKILL.md) — **找词 Agent（Keyword Discovery）**：多源免费挖词、PubSpy 新站监控、51 词根拓词、RDAP 域龄去伪（剥离 >6 个月老站）、裸核心词还原。
  - [`.agents/skills/keyword-auditor/SKILL.md`](.agents/skills/keyword-auditor/SKILL.md) — **审核 Agent（Keyword Auditor）**：基于 `5 层 26 维（0/3/5 三档）+ 4 条一票否决（V1~V4）` 评分卡输出固定四段交付物（优先级排序、审核主表、执行清单、风险与未查项清单）。
- **核心配置**：
  - [`config/audit_scorecard_26d.csv`](config/audit_scorecard_26d.csv) — 26 维 + `V1~V4` 评分卡标准配置表
  - [`config/seeds.json`](config/seeds.json) — 51 个工具词根、对标 Sitemap 与商标风控词表
  - [`config/.env.example`](config/.env.example) — 环境变量模板（真实密钥放本地 `config/.env`，已 Git 忽略）
- **核心引擎**：`keyword_radar/`（采集器 `collectors/`、分析与审核引擎 `analyzers/audit_agent.py`、统一流水线 `pipeline.py`、命令行 `cli.py`）

## 快速使用

```bash
# 1) 一条命令串联：免费找词 → 精选候选补齐 SERP/RDAP/Trends → 26 维审核
python3 -m keyword_radar.cli radar-audit --collect --limit 8 --mode standard

# 2) 指定候选词深审 + 实抓对手定价页（#24 严禁凭出价猜变现）
python3 -m keyword_radar.cli radar-audit --keywords "roblox thumbnail maker" "ai svg generator" --mode deep --probe-pricing

# 3) 独立跑批量 JSON 评分卡审核（含 DR / KD / 流量 / 行为分位）
python3 -m keyword_radar.cli audit --batch-json output/audit_benchmark_input.json --mode deep --out-md output/audit_report.md --out-csv output/audit_report.csv
```

## 独立迭代与回归测试

- **迭代找词规则**：修改 `keyword_radar/collectors/`、`config/seeds.json` 与 `.agents/skills/keyword-discovery/SKILL.md`
- **迭代审核规则**：修改 `config/audit_scorecard_26d.csv`、`keyword_radar/analyzers/audit_agent.py` 与 `.agents/skills/keyword-auditor/SKILL.md`
- **运行全量单测**：
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
  ```
