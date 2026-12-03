# 新 Agent 快速初始化指南（AGENT_BOOTSTRAP）

> 当你切换到一个全新 Agent / 新平台 / 新机器时，只需要让新 Agent 先阅读本文件，即可在 1 分钟内继承你的个人偏好、工具清单与知识资产地图。

## Step 1：加载主人画像与全局规则
1. 阅读 [`00-profile/owner-profile.md`](../00-profile/owner-profile.md) —— 掌握主人的沟通风格、业务重点与交付标准。
2. 阅读 [`01-bootstrap/rules/global-rules.md`](./rules/global-rules.md) —— 掌握脱敏后的全局站长配置与安全红线。
3. 阅读 [`01-bootstrap/rules/cross-agent-curation-protocol.md`](./rules/cross-agent-curation-protocol.md) —— 了解如何将有价值的会话产物投递给「沉淀」。

## Step 2：按角色参考现有 Agent 人设（可选）
- 总控型助手：[`01-bootstrap/agents/hermes/`](./agents/hermes/)
- 数据抓取与清洗助手：[`01-bootstrap/agents/data-finder/`](./agents/data-finder/)
- 资产与知识沉淀助手：[`01-bootstrap/agents/curator/`](./agents/curator/)

## Step 3：恢复核心能力（Skills & MCP）
- **Skills（34 个）**：见 [`02-ai-craft/skills/INDEX.md`](../02-ai-craft/skills/INDEX.md)，可按需将对应分类目录复制到新 Agent 的 skills 路径（建议统一挂共享目录，避免多份重复）。
- **MCP（2 个）**：见 [`02-ai-craft/mcp/README.md`](../02-ai-craft/mcp/README.md) 与 [`mcp_config.template.json`](../02-ai-craft/mcp/mcp_config.template.json)，填入本地密钥后启用。

## Step 4：按任务定位知识资产
- 浏览全库目录树：[`TREE.md`](../TREE.md)
- 机器可读资产台账：[`manifests/inventory.json`](../manifests/inventory.json)
- 临时待归类内容：[`99-inbox-triage/PENDING.md`](../99-inbox-triage/PENDING.md)

## 安全红线（所有 Agent 必须遵守）
- **严禁**将真实 API Key、Token、Cookie、个人隐私凭证写入本仓库。
- 所有外发与同步前必须经过脱敏检查。
