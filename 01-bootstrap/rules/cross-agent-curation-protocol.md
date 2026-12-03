---
title: 多 Agent 协作与 LLM-Wiki 沉淀协议
created: 2026-12-03
updated: 2026-12-03
category: 新 Agent 初始化 / 规则
tags: [多Agent, 协作投递, LLM-Wiki]
---

# 多 Agent 协作与 LLM-Wiki 沉淀协议

- **零本地轮询、零无意义全盘定时同步**：只在会话产出高价值成果或主人按需触发时运行。
- **生产方顺手投递命令（Orca）**：
  ```bash
  orca orchestration send --to bot:沉淀 --type handoff \
    --subject "沉淀候选：<一句话主题>" \
    --body "来源：<Bot/任务>\n路径/内容：<绝对路径或正文>\n价值说明：<为何值得沉淀>"
  ```
- **接收方执行 LLM-Wiki 5 步闸门**：详见 [`01-bootstrap/skills/bai-knowledge-curator/SKILL.md`](../skills/bai-knowledge-curator/SKILL.md)（价值准入 → 查重四选一 `SKIP/MERGE/CREATE/TRIAGE` → 标准 Frontmatter → 脱敏扫描 → 刷新 `WIKI_INDEX.md` & `TREE.md` 并推送）。
