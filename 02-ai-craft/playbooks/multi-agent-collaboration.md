---
title: 多 Agent 分工与协作姿势
created: 2026-12-03
updated: 2026-12-31
last_verified: 2026-12-31
category: AI 使用姿势与能力 / Playbooks
tags: [多Agent, Orca, 协作姿势, 分工边界, Codex, 三模型黑盒互评]
cross_refs:
  - 01-bootstrap/rules/global-rules.md
  - 01-bootstrap/rules/website-change-rules.md
  - 06-life-and-personal/quant-investing/baiquant/baiquant-factor-model-v2.md
  - 06-life-and-personal/quant-investing/baiquant/baiquant-v4-backtest-and-r3c-paper-baseline.md
---

# 多 Agent 分工与协作姿势

## 一、角色分工矩阵

| Agent | 定位 | 擅长任务与职责边界 | 协作接口 |
|---|---|---|---|
| **作战全能机器人（Gemini 模型）** | 策略分析、方案设计与验收把关 | **Gemini 负责分析问题、制定方案与审核验收，绝不直接动手改站/改码**；所有具体干活执行统一派发给 **Codex** | 派单给 Codex 执行，完成后交回验收；有长期规则/方法论沉淀时 handoff 给 `沉淀` |
| **Codex** | 统一干活与工程执行专员 | 负责全部具体动手实施：GeFei 建站改稿、外部站改码、代码修补与脚本开发 | 承接 Gemini（作战全能机器人）派单，执行完毕交回审核验收 |
| **Hermes** | 总控型 AI 助手 | 出海工具站统筹、找词与趋势决策、公众号写稿、装修选材、自动化工作流 | 产出高价值成果时 handoff 给 `沉淀` |
| **找数据** | 网页抓取与找词雷达专员 | 9 通道 3 段式统一找词雷达、Scrapling（`--ai-targeted`）动态/静态抓取、外链目录池维护、竞品站点报表 | 产出报表、雷达升级或目录池更新时 handoff 给 `沉淀` |
| **量化机器人** | A 股量化投研与风控策略专员 | BaiQuant 因子模型设计、数据验证、边界测试与每日收盘决策单 | 定稿基线策略与方法论时 handoff 给 `沉淀` |
| **沉淀** | 个人 AI 资产与 LLM-Wiki 管家 | 价值筛选、LLM-Wiki 去重融合、精细分类、严格脱敏、同步 `baiqwe/Bai`、待确定区提醒 | 接收 `@沉淀` / handoff；封装为可迁移 Skill `bai-knowledge-curator` |

## 二、主人明确的刚性协作边界（2026-12-26）

- **模型级分工：Gemini 负责分析验收，Codex 负责具体干活**：
  - **Gemini（作战全能机器人等分析/主控角色）**：负责问题诊断、制定方案、审 Diff 与审核验收，**不再直接动手改站或改码**。
  - **Codex**：统一负责所有具体干活执行（包括 GeFeiSites 建站改稿、外部独立站改码、具体 Bug/SEO/UI 修补），完成后交回 Gemini 审核验收。
  - 所有网站改动同步遵守 [`01-bootstrap/rules/website-change-rules.md`](../../01-bootstrap/rules/website-change-rules.md) 的 L0/L1/L2 分级审批保护规则。

## 三、高风险架构设计姿势：多模型独立黑盒设计 + 交叉盲审收敛（三方 → 四方闭环，2026-12-31 实战验证）

适用于量化风控、系统架构、关键商业决策等**单模型易产生盲区或逻辑死锁**的高风险设计任务：
1. **Round 1（独立黑盒设计）**：将同一份约束需求分别交给 **Antigravity / Claude / Codex**（并可引入 **DeepSeek Harness `dsh`** 形成四方独立视角）独立完成完整方案（彼此不可见，防锚定效应与从众偏误）。
2. **Round 2+（交叉盲审与受控迭代）**：交叉审阅暴露隐藏时序冲突、未来函数、动作矛盾、死锁条件与过拟合隐患，配合固定数据集与确定性脚本逐轮受控验证。
3. **Final（单一真源冻结收敛）**：吸收各家最强机制、剔除证伪路径，收敛为单一权威规则表（Single Source of Truth）交主人拍板。
- **标杆案例**：[`BaiQuant V2.2.2 决策因子规范`](../../06-life-and-personal/quant-investing/baiquant/baiquant-factor-model-v2.md) 与 [`BaiQuant V4 R1–R3 四方回测及 R3_C 前瞻纸盘定稿`](../../06-life-and-personal/quant-investing/baiquant/baiquant-v4-backtest-and-r3c-paper-baseline.md)（四方评审闭环将 50 万 5 年回测从 V2.1 `-3.85%` 稳步收敛至 `R3_C +24.38% / MDD 4.98% / LOYO 全正`）。
