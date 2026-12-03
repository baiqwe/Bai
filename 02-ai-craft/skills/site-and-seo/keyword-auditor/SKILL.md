---
name: keyword-auditor
description: 独立站关键词审核 Agent（Keyword Auditor）。基于「5层 26维（0/3/5三档）+ 4条一票否决 + 固定四段交付物」评分卡对候选词做严格建站可行性审查。当用户要求“审核这批词、判断是否适合建站、跑26维评分卡、复核最弱占位者/可争席位/对手定价、迭代审核规则”时使用。
---

# Keyword Auditor Skill（审核 Agent）

本 Skill 专职**“候选词硬核审查 → 一票否决 → 5 层 26 维打分 → 输出可执行立项结论”**，与找词 Agent（`keyword-discovery`）解耦，可独立迭代评分规则，也可通过 `radar-audit` 承接找词池。

## 适用工作目录与核心文件

- 工作目录：`/opt/data/home/orca/workspaces/orca-workspace/全自动`
- 评分卡配置表：[audit_scorecard_26d.csv](file:///opt/data/home/orca/workspaces/orca-workspace/全自动/config/audit_scorecard_26d.csv)（30 行：26 维 + `V1~V4`）
- 审核引擎代码：[audit_agent.py](file:///opt/data/home/orca/workspaces/orca-workspace/全自动/keyword_radar/analyzers/audit_agent.py)
- 单元测试：[test_audit_agent.py](file:///opt/data/home/orca/workspaces/orca-workspace/全自动/tests/test_audit_agent.py)

## 审核铁律（严禁违背）

1. **先走 4 条一票否决（`V1~V4`），再算加权分**：
   - `V1`：前十最弱占位者 DR > 40（必须已建档完整前十且最弱位不能用仅有前 2 名的榜首替代）。
   - `V2`：KD 高位（>=70）且前排为长期专营重兵（或 KD >= 85）。
   - `V3`：确认月搜 < 100 且不在新词/规划师更新真空期。
   - `V4`：主词是他人商标且拟直接用作主品牌名（若改非商标品牌名、词放路径/标题，则不触发 V4，仅 #19 扣分）。
   - **命中任意一条直接判 `不做`，`weighted_score = None`，不走加权分**。
2. **新词与老词分轨评审**：
   - **老词路线**：离散 **`0 / 3 / 5`** 三档 + 5 层加权（需求 25% / 竞争 30% / 承接 25% / 变现 10% / 时间与风险 10%）；`>= 3.2` 先做，`2.5~3.2` 第二档（能打但难），`< 2.5` 不做。
   - **新词路线**：不与老词混用 3.2 阈值；独立看趋势窗口、同质套壳数（`>= 5` 套壳且下滑直接不做，如 `seedance`）以及是否有 `DR<=15` / `<=1年` 新站占位（归入「新词练手」）。
3. **硬性字段与防编造底线**：
   - **#12 最弱占位者**（必须带位次 + 域名 + DR；10 年以上老域低 DR 标为「假弱位」）、**#13 行为可超越性**、**#14 盘面可争席位**（含先扣 `youtube / reddit / facebook / chromewebstore / play.google / fandom / .gov` 等平台占席）必须独立呈现、禁止省略。
   - **RDAP 域龄 ≠ 域名权重（DR）**：RDAP 只说明站新不新，不能替代 DR/KD 判强弱；当 Top-10 里 `>= 50%` 域名 RDAP 返回 `n/a` 且缺 DR 时，严禁按 `y1y=0` 误判为老站锁死，必须标「域龄覆盖不足、待补 DR」。
   - **结果不足 10 条 ≠ 空位多**：若首页结果 `< 10` 条但直拼/专营首页已占 `>= 50%`，属于新词召回不足且直拼已被抢占，并非空位多。
   - **禁止用 `gpts` 趋势倍数反推绝对日搜**：绝对量严格以 Google Ads 官方月均 + 最新一月为准；规划师截止月之后的当月新词标为「真空期」，不归入普通「待补量」。
   - 缺 `#12` 或 `#14` 等竞争硬字段时，**强制输出「待定（pending）」，不出加权分**。
   - **#24 对手实际收钱方式**：没读到真实价格页一律写 **`待调研`**，严禁凭 CPC/顶部出价反推。
   - 搜索量必须标明口径（`规划师月均 / 规划师最新` vs `难度报告估`），严禁混列；12 个月自峰值回落 `>= 45%` 标记为「退潮下滑」。

## 标准执行命令

- **批量审核外部 JSON（支持带 DR / KD / 流量 / 行为分位）**：
  ```bash
  # 常规 12 项海选（1,2,3,5,8,9,10,12,14,17,19,23）
  python3 -m keyword_radar.cli audit --batch-json output/audit_benchmark_input.json --mode standard --out-md output/audit_report.md --out-csv output/audit_report.csv

  # 深度追加 5 项（13,16,21,22,24）+ 实抓对手定价页
  python3 -m keyword_radar.cli audit --batch-json output/audit_benchmark_input.json --mode deep --probe-pricing --out-md output/audit_report.md --out-csv output/audit_report.csv
  ```
- **一键串联找词 + 审核（自动同步 Google Sheet `AI协作` → `关键词审核结果`）**：
  ```bash
  python3 -m keyword_radar.cli radar-audit --collect --limit 8 --mode standard
  # 如不想写表可追加 --no-sync-sheet
  ```
- **单独查询官方 Ahrefs 免费 DR（带 60 次/分限速与 SQLite 30 天缓存）**：
  ```bash
  python3 -m keyword_radar.cli dr example.com competitor.org --json
  ```
  - `radar-audit` 在配置 `AHREFS_API_KEY` 后会自动为前十 SERP 域名补齐真实 **Domain Rating by Ahrefs** 并直接参与 `V1`（最弱占位者 DR > 40）与 `#12` 判定。
  - **边界提示**：DR 仅作初筛信号（接口不返回引用域数与真实流量），**严禁用 Open PageRank 顶替 DR**；对外展示时保留署名 `Domain Rating by Ahrefs`。

## 固定四段交付物

每次审核结论必须包含：
1. **优先级排序**：先做 / 第二档（能打但难）/ 新词练手 / 待定 / 不做（每条附硬依据）。
2. **审核主表**：词 → 路线 → 月均/最新月（标口径）→ KD → 最弱占位者 → 可争席位 → 顶部出价 → 对手收钱 → 得分 → 结论。
3. **执行清单**：首页主词 + 第二词、具体目标挤掉位次、页面形态与非商标域名策略、自然 RD & 目录型外链放大预算、第一版完成标准。
4. **风险与未查项清单**：硬性三项、大厂/单域占席、快照时效天数、所有 `待补/待调研` 项。

## 如何独立迭代本 Skill

- 调评分卡说明/权重/门槛：改 [audit_scorecard_26d.csv](file:///opt/data/home/orca/workspaces/orca-workspace/全自动/config/audit_scorecard_26d.csv) 与 [audit_agent.py](file:///opt/data/home/orca/workspaces/orca-workspace/全自动/keyword_radar/analyzers/audit_agent.py)。
- 每次改完必须跑回归单测并用基准用例验收：
  ```bash
  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests/test_audit_agent.py -v
  ```
