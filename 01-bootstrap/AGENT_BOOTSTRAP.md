---
title: 新 Agent 一键初始化总纲（AGENT_BOOTSTRAP）
created: 2026-12-03
updated: 2026-12-03
category: 新 Agent 初始化
tags: [Bootstrap, 初始化, Skill, 迁移]
---

# 新 Agent 一键初始化总纲（AGENT_BOOTSTRAP）

> **只需把仓库地址交给任意新 Agent（Claude Code / Codex / Antigravity / Cursor / OpenClaw / Hermes）**，它就能通过本文件 + 内置 Skill [`bai-knowledge-curator`](./skills/bai-knowledge-curator/SKILL.md) 自动继承你的全部资产、偏好与 LLM-Wiki 沉淀能力。

## 给新 Agent 的一键复制指令
```text
请读取我的个人 AI 资产库 https://github.com/baiqwe/Bai：
1. 先阅读 README.md、01-bootstrap/AGENT_BOOTSTRAP.md 和 00-profile/owner-profile.md，对齐我的背景与交付偏好；
2. 加载并启用 01-bootstrap/skills/bai-knowledge-curator/SKILL.md 作为你的知识沉淀与 LLM-Wiki 去重融合能力；
3. 参考 02-ai-craft/skills/INDEX.md 与 02-ai-craft/mcp/README.md 核对当前环境缺少的能力并向我汇报。
```

## 初始化标准步骤
1. **身份与偏好对齐**：读取 [`00-profile/owner-profile.md`](../00-profile/owner-profile.md) 与 [`01-bootstrap/rules/global-rules.md`](./rules/global-rules.md)。
2. **启用核心沉淀 Skill**：安装或加载 [`01-bootstrap/skills/bai-knowledge-curator/SKILL.md`](./skills/bai-knowledge-curator/SKILL.md)（内含 LLM-Wiki 查重脚本 `wiki_dedup_check.py` 与安全脱敏脚本 `sanitize_check.py`）。
3. **恢复业务 Skills（35 个）**：见 [`02-ai-craft/skills/INDEX.md`](../02-ai-craft/skills/INDEX.md)，优先挂载共享目录，避免重复副本。
4. **恢复 MCP 模板（2 个）**：参考 [`02-ai-craft/mcp/mcp_config.template.json`](../02-ai-craft/mcp/mcp_config.template.json) 在本地注入真实凭证。
5. **加载知识索引**：先读 [`WIKI_INDEX.md`](../WIKI_INDEX.md) 与 [`TREE.md`](../TREE.md)，所有新沉淀必须遵循 **LLM-Wiki 去重融合原则（不重复累加）**。
