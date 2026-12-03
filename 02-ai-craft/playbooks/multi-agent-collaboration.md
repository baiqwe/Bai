---
title: 多 Agent 分工与协作姿势
created: 2026-12-03
updated: 2026-12-03
category: AI 使用姿势与能力 / Playbooks
tags: [多Agent, Orca, 协作姿势]
---

# 多 Agent 分工与协作姿势

| Agent | 定位 | 擅长任务 | 协作接口 |
|---|---|---|---|
| **Hermes** | 总控型 AI 助手 | 出海工具站统筹、找词与趋势决策、公众号写稿、装修选材、自动化工作流 | 产出高价值成果时 handoff 给 `沉淀` |
| **找数据** | 网页抓取与数据清洗专员 | Scrapling（`--ai-targeted`）动态/静态抓取、外链目录池维护、竞品站点报表 | 产出报表或目录池更新时 handoff 给 `沉淀` |
| **沉淀** | 个人 AI 资产与 LLM-Wiki 管家 | 价值筛选、LLM-Wiki 去重融合、精细分类、严格脱敏、同步 `baiqwe/Bai`、待确定区提醒 | 接收 `@沉淀` / handoff；封装为可迁移 Skill `bai-knowledge-curator` |
