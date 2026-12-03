# 全局规则与站长配置（脱敏版）

> 同步自本地 `~/.gemini/config/GEMINI.md`（2026-12-03），敏感邮箱已脱敏为占位符。

## 站长常用配置
- **站长收件邮箱**：`<OWNER_EMAIL>`（在本地 `GEMINI.md` 中配置真实邮箱）
  - 为 GeFeiSites 站点配置 `email_routing`（如 `contact@<域名>` 转发）、填写联系/收件邮箱或需要用到站长邮箱时，直接读取本地配置使用，无需重复询问。

## 跨 Agent 资产沉淀约定
- 当会话中产出**可复用的方案、方法论、调研报告、成稿、工具选型、或新增/修改了 Skill 与 MCP** 时，主动通过 Orca 协作消息（`orca orchestration send --to bot:沉淀 --type handoff`）将摘要与文件路径投递给「沉淀」，由其自动分类、脱敏并更新至 `baiqwe/Bai`。
- 拿不准分类的内容由「沉淀」暂存至 `99-inbox-triage/`，定期提醒主人确认。
