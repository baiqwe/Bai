---
title: 全局规则与站长配置（脱敏版）
created: 2026-12-03
updated: 2026-12-03
category: 新 Agent 初始化 / 规则
tags: [全局规则, 站长配置, 脱敏]
---

# 全局规则与站长配置（脱敏版）

## 站长常用配置
- **站长收件邮箱**：`<OWNER_EMAIL>`（在本地 `GEMINI.md` 配置真实值）
  - 为 GeFeiSites 配置 `email_routing`（如 `contact@<域名>`）、填写联系邮箱时直接读取本地配置使用。

## 网站改动

- 执行网站改动前，先阅读[网站改动规则](./website-change-rules.md)。

## 跨 Agent 自动沉淀约定
- 会话中产出具有长期复用价值的成果（报告、方法论、成稿、前端/建站经验、爬虫/搜词脚本、新 Skill/MCP、新偏好）时，主动投递给 `沉淀` 或直接调用 `bai-knowledge-curator` Skill 按 LLM-Wiki 流程查重融合、脱敏并推送至 `baiqwe/Bai`。
- **绝不重复累加**：已有同主题页面时原地融合更新，无增量则跳过。
