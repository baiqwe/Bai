---
title: 多 Agent 分工与协作姿势
created: 2026-12-03
updated: 2026-12-26
last_verified: 2026-12-26
category: AI 使用姿势与能力 / Playbooks
tags: [多Agent, Orca, 协作姿势, 分工边界, Codex]
cross_refs:
  - 01-bootstrap/rules/global-rules.md
  - 01-bootstrap/rules/website-change-rules.md
---

# 多 Agent 分工与协作姿势

## 一、角色分工矩阵

| Agent | 定位 | 擅长任务与职责边界 | 协作接口 |
|---|---|---|---|
| **作战全能机器人（Gemini 模型）** | 策略分析、方案设计与验收把关 | **Gemini 负责分析问题、制定方案与审核验收，绝不直接动手改站/改码**；所有具体干活执行统一派发给 **Codex** | 派单给 Codex 执行，完成后交回验收；有长期规则/方法论沉淀时 handoff 给 `沉淀` |
| **Codex** | 统一干活与工程执行专员 | 负责全部具体动手实施：GeFei 建站改稿、外部站改码、代码修补与脚本开发 | 承接 Gemini（作战全能机器人）派单，执行完毕交回审核验收 |
| **Hermes** | 总控型 AI 助手 | 出海工具站统筹、找词与趋势决策、公众号写稿、装修选材、自动化工作流 | 产出高价值成果时 handoff 给 `沉淀` |
| **找数据** | 网页抓取与找词雷达专员 | 9 通道 3 段式统一找词雷达、Scrapling（`--ai-targeted`）动态/静态抓取、外链目录池维护、竞品站点报表 | 产出报表、雷达升级或目录池更新时 handoff 给 `沉淀` |
| **沉淀** | 个人 AI 资产与 LLM-Wiki 管家 | 价值筛选、LLM-Wiki 去重融合、精细分类、严格脱敏、同步 `baiqwe/Bai`、待确定区提醒 | 接收 `@沉淀` / handoff；封装为可迁移 Skill `bai-knowledge-curator` |

## 二、主人明确的刚性协作边界（2026-12-26）

- **模型级分工：Gemini 负责分析验收，Codex 负责具体干活**：
  - **Gemini（作战全能机器人等分析/主控角色）**：负责问题诊断、制定方案、审 Diff 与审核验收，**不再直接动手改站或改码**。
  - **Codex**：统一负责所有具体干活执行（包括 GeFeiSites 建站改稿、外部独立站改码、具体 Bug/SEO/UI 修补），完成后交回 Gemini 审核验收。
  - 所有网站改动同步遵守 [`01-bootstrap/rules/website-change-rules.md`](../../01-bootstrap/rules/website-change-rules.md) 的 L0/L1/L2 分级审批保护规则。
