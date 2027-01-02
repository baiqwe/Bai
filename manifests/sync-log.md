# 资产沉淀与同步日志

## 2027-01-02 — 跨 Bot 投递沉淀：[MERGE] BaiQuant `V6.3_CLEAN` 56 账本封版定稿（2027-01-04 正式主基线，NOCHASE 证伪淘汰）
- `[MERGE]` 原地融合升级 `06-life-and-personal/quant-investing/baiquant/baiquant-v6-3-dividend-data-pitfalls-and-clean-audit.md`（保持 66 篇权威 Wiki 页，不新建碎片页）并留档完整原报 `raw-reviews/v6_3_gate2_report.md` — 新增第五章完整归档 Item #454 Gate 2 56 本账 / `52,376` 账户日离线核验：三大 P0 污染清零（假高息 `52→0`、假削息 `20→0`、银行 OCF 单卖 `95→0`），正式封版 **`V6.3_CLEAN`** 为 2027-01-04 建议盘主基线（两档滚动 3 年 `12/12` 全正、9 年 `+59.44%` / `×2` `+41.49%` / MDD `6.94% / 5.92%`，银行 OCF 留仓 250 日配对胜现金 `+16.28%` / `11/12` 日正，同步诚实记录 `2020–2022` 仅 `+123.24` 元安全余量与 `2026-12-30` T2 全池 0 新开快照），并严格按预设规则淘汰 `V6.3_C2_NOCHASE`（`×1` `2020–2022` `-0.436%`、`×2` 去最大赢家 `-3,098.19` 元）。
- `[MERGE]` 同步更新 `baiquant-v6-multisector-blueprint.md`、`baiquant-factor-model-v2.md`、`WIKI_INDEX.md`（66 篇）、`TREE.md` 与 `manifests/inventory.json`。

## 2027-01-02 — 跨 Bot 投递沉淀：[CREATE/MERGE] BaiQuant V6.3 四方交叉审计：A 股红利三大 P0 数据口径坑、统计幻觉破案与 `V6.3_CLEAN` 收敛定稿
- `[CREATE]` `06-life-and-personal/quant-investing/baiquant/baiquant-v6-3-dividend-data-pitfalls-and-clean-audit.md`（及 `raw-reviews/v6_3_r2_{antigravity,codex,claude,deepseek_clean}.md` 4 份原稿归档）— 系统沉淀量化机器人 Item #452 四模型独立只读复算实锤的 A 股红利三大 P0 数据口径陷阱（365 日窗口除权双计伪造高息、中期+末期拆期分红致 100% 假削息误杀、银行 `OCF不足` 存贷款摆动错配）、两大统计幻觉破案（`geometry>pass` 辛普森悖论、`EXIT` 78% 跨轨现金挤占悖论），以及 4/4 全票收敛的 `V6.3_CLEAN`（零自由度纠偏）+ `C2_NO_CHASE`（零参数不追高开）防过拟合裁决与 2027-01-04 开盘前必修扫描口径。
- `[MERGE]` 同步在 `baiquant-v6-multisector-blueprint.md` 与 `baiquant-factor-model-v2.md` 补全 V6.3 P0 纠偏警示与双向交叉链接；刷新 `WIKI_INDEX.md`（66 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2027-01-02 — 跨 Bot 投递沉淀：[CREATE/MERGE] Cloudflare D1 雷达库空间膨胀定位、自动 GC 与零付费保护治理实战
- `[CREATE]` `03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/cloudflare-d1-bloat-gc-and-zero-cost-guard-2027-01.md` — 归档找数据 Bot（Item #422，`baiqwe/radar-intelligence` `main@02a6501` 实盘验证）Cloudflare D1 雷达库治理全案：定位 `needs-*`/`flow-*`/`slice-*` 孤立页（87.33 MB / 4,586 行）叠加 `ops/capacity.py` 900s 字节预留双计数致撞 340 MB 停机线；固化先 `0600` 备份再安全 GC（`288.51 MB → 202.94 MB`）、`ops/graph_gc.py` 发布后自动回收（实盘盘中 `244.17 MB → 207.72 MB`）、仅清理无依赖历史库 `gptimage2-staging`（释放 `100.96 MB`），以及 `d1 info` vs `d1 list` 缓存差、Free/Paid 套餐核验与 ARM64 误装 x86-64 `gh` 避坑（已严格脱敏私有域名、D1 实例后缀与本地绝对路径）。
- `[MERGE]` 在 `infra-notes.md` 与 `03-site-building/01-keyword-discovery/radar-and-sources/README.md` 补全双向交叉链接；刷新 `WIKI_INDEX.md`（65 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2027-01-01 — 跨 Bot 投递沉淀：[CREATE/MERGE] 重交互 Local-First 工具站开源技术选型 & A7s Builder 1.8.0 实查融合
- `[CREATE]` `03-site-building/03-product-and-frontend/core-features-and-tools/local-first-interactive-tool-stack.md` — 归档作战全能机器人基于 A7s Builder 1.8.0 实查与 OC 工作台场景沉淀的重交互 Local-First 工具站五大开源模块选型（`dexie`+`zustand`/`zundo`+`browser-fs-access`+`fflate`、`@xyflow/react` 双向弯曲边+圆形辐射布局、`@dnd-kit`+`gsap`+`@zumer/snapdom`、`mediabunny` WebCodecs 纯前端 9:16 MP4、`docx`+`@react-pdf/renderer`+防剧透单文件 HTML 百科）、3 条工程避坑铁律（重包懒加载守 `bundle-budget`、SSR+`<ClientOnly>` 分层、免登录一次性买断 License Key）与三周落地节奏（已脱敏移除本机工作区路径）。
- `[MERGE]` 同步升级 `03-site-building/03-product-and-frontend/templates-and-frameworks/a7s-builder-starter.md`（补充 1.8.0 实测依赖栈、`playwright.commerce`、`bundle-budget` 与 Admin MCP 联动）、`core-features-and-tools/README.md` 与 `global-oc-seo-research-2026-12-29.md` 双向交叉链接；刷新 `WIKI_INDEX.md`（64 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[MERGE] BaiQuant V6.2 买卖点体检与 84 账本定稿（`V6.2_DY5` 首个 12/12 滚动双费全正主基线）
- `[MERGE]` 原地融合升级 `06-life-and-personal/quant-investing/baiquant/baiquant-v6-multisector-blueprint.md`（保持 63 篇权威 Wiki 页，不重复建碎片页）并留档完整原报 `raw-reviews/v6_2_report.md` — 新增第八章归档 Item #373 Part A 独立信号体检（`dy ≥ 5%` 120d 中位 `+7.25%`/正率 `74.61%`/触 `-10%` 仅 `12.80%`；T1 `2R卖1/3+3.5ATR` 带内期望 `+6.84%` vs `+5.39%`；`geometry` 20d 中位 `+1.53%` 短期有效）与 Part B 84 账本对照，确立 **`V6.2_DY5`** 为 **2027-01-04 建议盘主基线**（9 年 `+63.57%` / `×2` `+41.93%` / MDD `6.48%`，6 个滚动 3 年窗双费 **`12/12` 全正**，最差窗 `+3.76%` / `+3.54%`），`DCA`/`EXIT`/`FULL` 未过组合关、仅保留人工观察项。
- `[MERGE]` 同步更新 `baiquant-factor-model-v2.md`、`WIKI_INDEX.md`（63 篇）、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[MERGE] BaiQuant V6.1 最小修复 70 组账本裁决（TRIM 工程胜出 / COOL·STOP15·AB 证伪）
- `[MERGE]` 原地融合升级 `06-life-and-personal/quant-investing/baiquant/baiquant-v6-multisector-blueprint.md`（保持 63 篇权威 Wiki 页，不重复建碎片页）并留档完整原报 `raw-reviews/v6_1_report.md` — 新增第七章归档 Item #371 70 组本地账本裁决：保留 `V6.0` 正式基线，证伪淘汰 `COOL`（60 日冷却致 `22–24` 退 `-7.09pp`）、`STOP15`（放回撤降收益）与 `AB`（9 年 `×1` 暴损 `-12.12pp`）；**`V6.1_TRIM`** 精准根治 T2 碎单死循环（减仓 `276 → 3`、碎单 `50 → 0`、成交 `-73.52%`、T2 胜率 `40.58% → 51.56%`、9 年 `+61.45%` / `×2` `+40.89%` / MDD `7.77%` / 去 2025 `+28.90%`），因六窗中位收益略降与 `×2` 费用降幅未达 25% 暂不替换，留作 2027 与 `V6.0` 并行前瞻纸盘验证。
- `[MERGE]` 同步更新 `baiquant-factor-model-v2.md`、`WIKI_INDEX.md`（63 篇）、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[MERGE] BaiQuant 双基线 V4 / V6.0 滚动 3 年（24 组）+ 连续 9 年（4 组）稳健性与路径依赖验证
- `[MERGE]` 原地融合升级 `06-life-and-personal/quant-investing/baiquant/baiquant-v6-multisector-blueprint.md`（保持 63 篇权威 Wiki 页，不重复建碎片页）并留档完整原报 `raw-reviews/v4_v6_rolling_report.md` — 新增第六章完整归档 Item #369 28 条本地缓存核验账本：`V6.0`（`E1_DIV`）在 6 个滚动 3 年窗口 **`6/6` 正收益**（中位 `+12.30%`，`5/6` 领先 `V4`），`2018–2026` 连续 9 年 **`+52.26%`** / 去 2025 其余 8 年仍赚 **`+26.31%`**（×2 `+23.22%`）、MDD 仅 `7.95%`（同期沪深 300 `-1.99%` / MDD `45.60%`），同时诚实记录 `2020–2022` 最脆弱窗（×1 `+0.17%` / ×2 `-1.81%`）与新易盛同日买卖差 `18,484` 元的路径依赖量化铁证。
- `[MERGE]` 同步更新 `baiquant-v4-backtest-and-r3c-paper-baseline.md`、`baiquant-factor-model-v2.md`、`WIKI_INDEX.md`（63 篇）、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[MERGE] BaiQuant V6.0 Gate 1 20 组双周期实证（E1_DIV 突破 / T4 证伪 / T3 消费门对照）
- `[MERGE]` 原地融合升级 `06-life-and-personal/quant-investing/baiquant/baiquant-v6-multisector-blueprint.md`（不新建重复碎片页，保持 63 篇权威 Wiki 架构）并留档完整原报 `raw-reviews/v6_gate1_report.md` — 纳入 Item #368 20 组双周期真实账本结果：`E1_DIV`（`V4_R3_C` 科技 + `T2` 红利公用）首次打破低仓位与死锁瓶颈（中位仓位 `24.49%–28.90%`、两窗空仓各仅 `4` 天、22–26 `+42.08%`/×2 `+32.72%`/去前二 `+22.37%`/MDD `9.30%`/Sharpe `1.21`、18–22 `+6.09%`/MDD `6.70%`）；同时记录 `T4` 周期轨前窗虚假暴利证伪（藏格矿业单票停用重跑从 `15.69%` 骤降至 `6.14%`、后窗 `T4` 净亏 `-22,267` 元）及 `T3` 消费宽度门跨窗方向不一致。
- `[MERGE]` 同步更新 `baiquant-factor-model-v2.md` 演进摘要、`WIKI_INDEX.md`（63 篇）、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[CREATE/MERGE] BaiQuant V6.0 多板块分轨架构蓝图（四方两轮互评）+ R3_C 扩池实证
- `[CREATE]` `06-life-and-personal/quant-investing/baiquant/baiquant-v6-multisector-blueprint.md` — 归档 Antigravity / Claude / Codex / DeepSeek Harness 四方两轮互评收敛的 BaiQuant V6.0 全市场多板块分轨蓝图（4+1 互斥分轨、轨内独立冷却 + 120–252 日滚动峰值防死锁与 6%–8% 探针仓位、三阶务实仓位晋级标准与 Gate 1 E1/E2/E3 最小受控实验矩阵）。
- `[MERGE]` 原地融合 Item #366（扩池 100 科技 + 放开 `C3_trend` 席位 20 组账本实证，证伪“单一科技扩池即可达 5–6 成仓位”——均仓最高 `8.90%`、中位 `0%`、`tier≥2` 为 `0` 天、`18–22` 从 `+5.99%` 反跌至 `+1.58%`）入 `baiquant-v4-backtest-and-r3c-paper-baseline.md`，留档完整原报 `raw-reviews/r3c_expand_report.md`，并在 `baiquant-factor-model-v2.md` 补全 V6.0 双向交叉链接；刷新 `WIKI_INDEX.md`（63 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[MERGE] BaiQuant 三大冻结版本 2018–2022 跨周期样本外回测与 V5_A 证伪
- `[MERGE]` 原地融合升级 `06-life-and-personal/quant-investing/baiquant/baiquant-v4-backtest-and-r3c-paper-baseline.md`（不新建重复碎片页，保持 62 篇权威 Wiki 架构）并留档完整原报 `raw-reviews/bt_2018_2022_report.md` — 新增 `V4_R3_C`、`V5_A`、`V3_A_high` 三大冻结版本在 2018–2022（1,215 交易日、熊牛熊完整周期）与 2022–2026 双周期标准/双费全维对照，明确 `V4_R3_C` 为唯一双周期双费全正策略（早期 `+5.99%`/MDD `4.42%`/5 自然年全正，后期 `+24.38%`/MDD `4.98%`），正式证伪 `V5_A` 高仓位+双 ETF 共享回撤锁机制（早期 `-4.78%`、786 天禁增、最长水下 910 日），同步揭示 60 股幸存者偏差与三版均缺乏高仓位跑赢证据的诚实边界。
- `[MERGE]` 同步更新 `baiquant-factor-model-v2.md` 演进摘要、`WIKI_INDEX.md`（62 篇）、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[CREATE/MERGE] BaiQuant V4 三轮回测与 R3_C 前瞻纸盘定稿（四方评审闭环）
- `[CREATE]` `06-life-and-personal/quant-investing/baiquant/baiquant-v4-backtest-and-r3c-paper-baseline.md`（及 `raw-reviews/v4_r{1,2,3}_report.md` 3 份完整原报归档）— 归档量化机器人引入 DeepSeek Harness（`dsh`）四方评审后的 R1/R2/R3 三轮 50 万 5 年受控回测、全维压测与 `2027-01-04` 前瞻纸盘定稿（主组 `R3_C`：`+24.38%`, MDD `4.98%`, 胜率 `60%`, 双费 `+17.42%`, 去 Top3 `+1.82%`, LOYO 全正；对照 `R3_A` 14/14 逐字节复现 `R2_D`）。
- `[MERGE]` 同步更新 `baiquant-factor-model-v2.md` 版本演进链与 `02-ai-craft/playbooks/multi-agent-collaboration.md`（升级为含 DeepSeek Harness 的四方评审闭环姿势）；刷新 `WIKI_INDEX.md`（62 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[MERGE] BaiQuant 决策因子模型原地升级至 V2.2.2（三方三轮会签 3/3 PASS 冻结定稿）
- `[MERGE]` 原地升级 `06-life-and-personal/quant-investing/baiquant/baiquant-factor-model-v2.md`（不新建重复版本文件，保持单一权威规范页）：从 V2.0 初始先验基线升级为基于 50 万 5 年真实回测与三轮红队会签 3/3 PASS 的 **V2.2.2 冻结定稿**（新增 PIT 唯一互斥三风格归轨、可执行 `Q/H/S` 公式与科技 65% 技术权重、取消 `20k` 死锁、闭合 `F/T_real/RR/2R₀` 止盈与止损冷却、`C3` 时点隔离、`W2` 盘中零未来数据独立分支、16 条验收边界用例与 Gate 0 验证重排）。
- 同步刷新 `WIKI_INDEX.md`（61 篇）、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-31 — 跨 Bot 投递沉淀：[CREATE/MERGE] BaiQuant 决策因子模型 V2.0 基线策略 & 三模型黑盒互评方法论
- `[CREATE]` `06-life-and-personal/quant-investing/baiquant/baiquant-factor-model-v2.md`（及 `raw-reviews/{r1,r2}_{antigravity,claude,codex}.md` 6 份三方互评原稿）— 归档量化机器人投递、主人拍板采纳的 A 股消费/科技偏左侧低频量化决策因子模型 V2.0 基线策略（8 条一票否决硬门禁、消费/科技双尺估值、5 条互斥路径、闭合跳空风险公式、跌停卖出待执行台账与无死锁空仓恢复试验）。
- `[MERGE]` 在 `02-ai-craft/playbooks/multi-agent-collaboration.md` 新增「量化机器人」角色并提炼「三模型独立黑盒设计 + 交叉互评收敛」高风险架构设计方法论，与 BaiQuant V2.0 建立双向交叉链接；刷新 `WIKI_INDEX.md`（61 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-29 — 跨 Bot 投递沉淀：[MERGE] 融合 OC 破圈方案 B 24 个上位大词定量核验与流量天花板测算
- `[MERGE]` 原地融合升级 `03-site-building/02-site-planning-and-architecture/niche-and-validation/global-oc-seo-30kw-quantitative-audit-2026-12-29.md`（不新建碎片文件，合并为两轮 54 词完整权威定量页）：新增 Option B 24 个泛写作/关系图/跑团上位词 Google Ads 量价、12 个高价值上位词哥飞版实时 SERP 穿透（验证 `character profile template` 6,600/KD 36、`character sheet maker` 1,900/KD 16.3、`relationship chart maker` 1,900/KD 33.8、`キャラクター 設定シート` 720/KD 7.2）、Top 8 优先大词与 6–12 个月 5万–12万流量天花板测算。
- `[MERGE]` 同步回填 `global-oc-seo-research-2026-12-29.md`、`decision-standards.md`、`05-research/deep-dives/README.md`，刷新 `WIKI_INDEX.md`（60 篇）、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-29 — 跨 Bot 投递沉淀：[CREATE/MERGE] 全球 OC 非 AI 工具赛道 30 词定量核验与标杆站拆解（GO 结论）
- `[CREATE]` `03-site-building/02-site-planning-and-architecture/niche-and-validation/global-oc-seo-30kw-quantitative-audit-2026-12-29.md` — 归档 `bot:找数据` 投递的英/日/韩/葡/西 30 词 Google Ads 量价趋势、12 重点词哥飞版实时 SERP/KD 穿透、6 个新老标杆站（`ocidol`/`relationmap`/`profileoc`/`relationcanvas`/`characterhub`/`unvale` + 黑马 `litmemo`/`worldos`）拆解及 Top 10 高量低难切入词清单。
- `[MERGE]` 原地回填 `global-oc-seo-research-2026-12-29.md` 第 6.3 节立项闸门状态为「✅ 已核验 → GO」，并同步更新 `decision-standards.md`、`05-research/deep-dives/README.md`、`WIKI_INDEX.md`（60 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-29 — 跨 Bot 投递沉淀：[CREATE/MERGE] 全球 OC 赛道 SEO 建站深度调研与投入产出分析
- `[CREATE]` `03-site-building/02-site-planning-and-architecture/niche-and-validation/global-oc-seo-research-2026-12-29.md` — 归档作战全能机器人投递的全球 OC 四大赛道 SEO 建站与 ROI 深度调研（六语种 Google Suggest 实测、Komiko AI 关停与 RelationCanvas 3 个月 18 页突围 RDAP/Sitemap 实证、No-AI 纯前端工具站立项方案与 Go/No-Go 定量验证标准）。
- `[MERGE]` 在 `decision-standards.md` 与 `05-research/deep-dives/README.md` 建立双向交叉引用，与 `05-research/deep-dives/` 已有 OC 三件套形成完整专题知识图谱；刷新 `WIKI_INDEX.md`（59 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-29 — Hermes 投递沉淀：[CREATE/MERGE] OC 赛道三件套（AI 宠物 MVP / OC 管理赛道含海外 / 链接手册）+ Oracle VPS 抗封 IP 加固 SOP
- `[CREATE]` `05-research/deep-dives/oc-ai-pet-competitor-research-mvp-2026-12.md` — 领养式 AI 宠物（OC × 真实宠物电子化）竞品调研与软件版 MVP 设计（14 个来源；芙崽/Ropet/QQ 宠物/捏Ta/Bside/星野猫箱/Rooti/萌宠芯；P0 六项、定价、12 周路线、访谈提纲）。
- `[CREATE]` `05-research/deep-dives/oc-management-market-research-2026-12.md` — OC 管理赛道深度调研 v2：用户画像与渠道、完整路径与痛点、国内管理/社区/AI 三类竞品、海外（Toyhouse/CharacterHub/UnVale/Refsheet 关停/World Anvil/Campfire/Fantasia Archive/Charactry）与 PC 端、60 个来源、原声吐槽与速查表。
- `[CREATE]` `05-research/deep-dives/oc-community-links-directory-2026-12.md` — OC 用户在哪 / 竞品在哪 / 资讯源链接手册（122 条可点链接 + 导入导出策略评估 + 痛点→功能对照）。
- `[CREATE]` `03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/oracle-vps-ip-block-hardening-2026-12.md` — Oracle Cloud VPS 抗 IP 封锁与失联加固 SOP（只留 Reality、下线 Hy2/SS2022、Tailscale、备用预留 IP、串口控制台需先设本地密码）。
- `[MERGE]` `03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/infra-notes.md` 补交叉链接；`sanitize_check.py` 白名单补 `<GOOGLE_SHEET_ID>` 占位符（原正则只匹配占位符本身，导致仓库自检 4 条误报）。
- 同步刷新 `WIKI_INDEX.md`（58 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-26 — 跨 Bot 投递沉淀：[MERGE] 作战全能机器人/Codex 协作分工边界 & 9通道3段式统一找词雷达升级
- `[MERGE]` `02-ai-craft/playbooks/multi-agent-collaboration.md` 与 `01-bootstrap/rules/global-rules.md` — 固化主人 2026-12-26 明确的模型级分工边界：Gemini 负责分析问题、制定方案与审核验收（不直接改站/改码），Codex 负责具体干活执行（GeFei 建站改稿、外部站改码、具体修补工作），完成后交回审核。
- `[MERGE]` `03-site-building/01-keyword-discovery/radar-and-sources/{keyword-radar-engine,new-term-radar-v2,README.md}`、`02-ai-craft/skills/site-and-seo/new-term-radar-v2/SKILL.md`、`seeds-51-roots.json`、`audit_scorecard_26d.csv` — 完整脱敏同步找数据 Bot 升级的 9 通道 3 段式统一找词雷达（`channels/` 9 大可插拔通道、`emd_checker.py`、`unified_runner.py`、`cli.py system-run`、115 项测试与兼容入口）。
- 同步刷新 `02-ai-craft/skills/INDEX.md`、`WIKI_INDEX.md`、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-17
- [MERGE] `02-ai-craft/skills/site-and-seo/google-site-analytics` 补齐只读授权、自动刷新、多站报表和离线测试，同步更新数据运营指南。

## 2026-12-15 — 跨 Bot 投递沉淀：[CREATE/MERGE] a7S Builder（Cloudflare 原生 AI 独立站开源建站基座）调研与用法
- `[CREATE]` `03-site-building/03-product-and-frontend/templates-and-frameworks/a7s-builder-starter.md` — 归档 `A7s-AI/a7s-builder`（MIT，TanStack Start + React 19 + Cloudflare Workers/D1/R2 + `cf@1.0.0` CLI + BF16/EvoLink + D1 原子积分 + Stripe/Dodo/Waffo 三渠道 + 8 语国际化 + `/mcp` + `create:starter` 用法与选型对照）。
- `[MERGE]` 在 `pro-templates-selection.md` 与 `05-operations-and-monetization/payment-and-saas/README.md` 补充双向交叉链接，并刷新 `WIKI_INDEX.md`（54 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-14 — 跨 Bot 投递沉淀：[CREATE] 公众号成稿《GPT-6.3 Astra发布》
- `[CREATE]` `04-content-creation/wechat-articles/2026-12-14/gpt-6-3-astra.md` — 基于 2026-12-11 OpenAI 官方博客、Artificial Analysis 评测与 HN 1,200+ 条讨论完成的去 AI 味深度成稿；同步刷新 `WIKI_INDEX.md`（53 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-14 — 跨 Bot 投递沉淀：[CREATE/MERGE] 新词监控雷达 V2 + 4 项写作/图表 Skill + Nano Banana 3 二轮成稿升级
- `[CREATE]` `02-ai-craft/skills/site-and-seo/new-term-radar-v2/` 与 `03-site-building/01-keyword-discovery/radar-and-sources/new-term-radar-v2/`（`README.md` + `new_term_radar_v2.py`）— 归档找数据 Bot 投递的新词监控雷达 V2（TestingCatalog/fal.ai/OpenRouter Day-0 + MakeViral.ai 病毒特效 + 活跃博客外链池差集 + 6 后缀 EMD 抢注快检 + 首日/第 3 天复读决策），并原地更新 `radar-and-sources/README.md`。
- `[CREATE]` `02-ai-craft/skills/content-and-media/{lieflat-charts,writing-dna-skill,lieflat-less-ai-tone,lieflat-gongwen}/` — 归档 Hermes 新装的 4 项写作/去 AI 味/数据图表/公文 Skill（剔除超大展示画廊图，保留完整可执行规范、模板与脚本）。
- `[MERGE]` 原地升级 `04-content-creation/wechat-articles/2026-12-09/nano-banana-3.md`（去 AI 味二轮优化、植入 `nanoban3.com`、切换写实封面 `cover.jpg`、咖啡馆三联图 `fig2-cafe-triptych.jpg` 与 Lupi 费用图 `fig3-api-pricing-lupi.png`，清理 2 张废弃旧图）。
- 同步刷新 `02-ai-craft/skills/INDEX.md`（40 项）、`WIKI_INDEX.md`（52 篇）、`TREE.md`、`README.md` 与 `manifests/inventory.json`。

## 2026-12-09 — 跨 Bot 投递沉淀：[CREATE] 公众号成稿《Google正式发布Nano Banana 3》
- `[CREATE]` `04-content-creation/wechat-articles/2026-12-09/nano-banana-3.md`（含 `imgs/` 下 1 张封面 + 3 张信息图：`cover.png`、`fig1-timeline.png`、`fig2-features.png`、`fig3-pricing.png`）— 基于 2026-12-08 Google 官方发布、DeepMind 模型卡、Fello AI 首日实测与 HN 讨论的公众号深度成稿。
- 同步刷新 `WIKI_INDEX.md`、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-06 — 跨 Bot 投递沉淀：[CREATE/MERGE] 零伤 SEO 文案 UI/UX 实机体检方法论、7 站共性避坑与 Playwright 巡检脚本
- `[CREATE]` `03-site-building/03-product-and-frontend/ai-ui-design/ui-ux-live-audit/` — 归档「四不动、四可改」零伤 SEO 契约、四维体检闭环、7 站 6 大高跳出率共性病灶清单、分批施工策略，以及脱敏参数化重构后的 Playwright 双端扫描脚本 `scripts/ui_ux_audit.mjs`（已移除所有临时签名 preview URL 与本地绝对路径）+ `scripts/targets.example.json`。
- `[MERGE]` 原地升级 `03-site-building/03-product-and-frontend/ai-ui-design/pro-templates-and-ai-design-skills.md`：补充 4 个社区设计 Skill 的上游 GitHub 仓库来源，并与 `ui-ux-live-audit/README.md` 建立双向交叉链接；刷新 `WIKI_INDEX.md`、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-06 — 跨 Bot 投递沉淀：[CREATE] GeFeiSites 全站 Git 主仓库双向同步脚本与标准目录规范（WebHub）
- `[CREATE]` `03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-git-sync/` — 归档 `baiqwe/webhub@0dad4db` 标准化同步方案与 3 个纯 Python 标准库脚本（`gfs_client.py`、`pull_sites.py`、`push_site.py` + `.env.example`），涵盖单页 JSON+Markdown 格式、迁移站签名 preview URL 静态资源兜底、`.sync_snapshot.json` 防覆盖锁与自动 `preview+check` 默认不发布机制。
- `[MERGE]` 在 `gefeisites-legacy-migration-playbook.md` 与 `infra-notes.md` 补全双向交叉链接，并刷新 `WIKI_INDEX.md`、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-06 — 跨 Bot 投递沉淀：[CREATE] GeFeiSites 老站零风险迁移指南 & 已起量工具站长尾拓词实践
- `[CREATE]` `03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-legacy-migration-playbook.md` — 融合 Hermes 投递（`baiqwe/webs@7ff7d13`：`esbuild+preact` 组件复用、`sync.py` 回写与 `build_static.py` 静态站导出）与 langostino 投递（切流前全量 `sitemap.xml` + `redirect_check` 零缺失验收、不叠加改 TDH/H1、`kind=legal` 消 `legal_missing`、修复 Next.js 暗色变量黑底黑字）。
- `[CREATE]` `03-site-building/04-seo-and-backlinks/on-page-and-technical-seo/safe-longtail-expansion-for-ranking-sites.md` — 已起量工具站零干扰长尾拓词与内链扩页实践（不动既有排名页 URL/TDH/H1，围绕平台兼容/彩蛋场景/字符盲区建独立页，页脚工具栏 + `/blog` 导流，并关联 `01-bootstrap/rules/website-change-rules.md`）。
- `[MERGE]` 在 `infra-notes.md` 与 `on-page-and-technical-seo/README.md` 补充双向交叉链接，刷新 `WIKI_INDEX.md`、`TREE.md` 与 `manifests/inventory.json`。

## 2026-12-03 — Codex 规则归档
- `[CREATE]` `01-bootstrap/rules/website-change-rules.md`：归档存量保护与网站改动审批规范，补充首页导航及索引。

## 2026-12-03 — v2 架构升级：[CREATE/UPGRADE] 可迁移 Skill + 建站 6 阶段细分 + 爬虫/雷达同步 + LLM-Wiki 引擎
- `[CREATE]` 封装可迁移核心 Skill `bai-knowledge-curator`（`01-bootstrap/skills/bai-knowledge-curator/` 及 `02-ai-craft/skills/agents-and-ops/bai-knowledge-curator/`），内置 `wiki_dedup_check.py` 与 `sanitize_check.py`，并在 `README.md` 提供给任意新 Agent 的一键启动指令。
- `[UPGRADE]` 将 `03-site-building/` 从 4 个粗目录重构为 **6 大阶段 × 15 个精细子目录**（找词挖掘 / 立项域名 / 建站前端 / SEO与外链 / 运营变现 / 爬虫与运维）。
- `[CREATE]` 完整脱敏同步爬虫与搜词雷达核心代码：`keyword_radar`、`new-term-radar`、`easystarter`、`gt_fetch`/Trends、303站 `sitemap-monitor`、`keyword-lab`、605+ `master_directory_pool.csv`、Cubox 外链合集、Playwright 自动外链脚本、`sync_google_sheet.py`。
- `[CREATE]` 建立 `WIKI_INDEX.md`（45 篇权威页）与 LLM-Wiki 5 步入库闸门（价值准入 + 查重 `SKIP/MERGE/CREATE/TRIAGE`，杜绝重复累加）。

## 2026-12-03 — v1 首次全量建库
- 初始化 8 大一级目录、34 个 Skills、2 个 MCP 脱敏模板、3 个 Agent 快照、待确定区与示范归档 UI 指南。
