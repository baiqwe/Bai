---
title: a7S Builder：Cloudflare 原生 AI 独立站开源建站基座调研与用法
created: 2026-12-15
updated: 2026-12-15
last_verified: 2026-12-15
category: 独立站与建站 / 建站开发与前端 / 模板与框架
tags: [a7S-Builder, Cloudflare, TanStack-Start, AI-SaaS基座, 支付与积分, 8语国际化]
cross_refs:
  - 03-site-building/03-product-and-frontend/templates-and-frameworks/pro-templates-selection.md
  - 03-site-building/05-operations-and-monetization/payment-and-saas/README.md
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-legacy-migration-playbook.md
source: butterflyray 会话调研 A7s-AI/a7s-builder
---

# a7S Builder：Cloudflare 原生 AI 独立站开源建站基座调研与用法

> **定位**：MIT 开源的 Cloudflare 全家桶 AI SaaS 独立站脚手架（刘小排 / Raphael AI 300 万月活同源架构），适合需要**独立账户体系、原子积分账本、多渠道收款、8 语 SEO 国际化与自带 `/mcp` 对外接口**的 AI 工具站/SaaS 快速起步。

---

## 一、核心入口与环境要求
- **GitHub 仓库**：`https://github.com/A7s-AI/a7s-builder`（MIT 协议）
- **AI Agent 总入口**：`https://builder.a7s.ai/start.md`（对应仓库 `START.md`，可直接喂给 Orca / Antigravity / Codex 引导建站）
- **环境硬性要求**：`Node.js >= 24.0.0` + `pnpm@10.34.5`

---

## 二、核心技术栈与内置商业化能力

| 维度 | 方案与约定 |
|---|---|
| **前端与全栈框架** | **TanStack Start + React 19** |
| **云基础设施（Cloudflare 原生）** | **Cloudflare Workers + D1 + R2**；**强制使用官方 `cf@1.0.0` CLI + `cloudflare.config.ts`，禁用 `wrangler`** |
| **默认 AI 模型通道** | 文本模型走 **BF16.ai**；多模态生图 / 视频 / TTS 走 **EvoLink** |
| **积分与三渠道支付** | 内置 **D1 原子积分账本** + **Stripe / Dodo / Waffo** 三渠道收款（覆盖订阅、积分包、一次性买断） |
| **增长、SEO 与开放能力** | 内置 **8 语国际化**、对外 **`/mcp`** 接口、**A7s.ai 归因分析** 与 `pnpm growth` 自动改版能力 |

---

## 三、标准用法（Agent 引导 & CLI 脚手架）

### 方式 1：直接喂给 AI Agent 自动初始化
将 `https://builder.a7s.ai/start.md` 直接提供给 Orca / Antigravity / Codex，让 Agent 按官方契约完成项目创建与配置。

### 方式 2：使用 CLI 按模块创建与增量扩展
```bash
# 1. 预演生成计划（先看将创建哪些文件与模块）
pnpm create:starter --target ../my-product --modules image,marketing,commerce,a7s --plan

# 2. 正式生成新项目
pnpm create:starter --target ../my-product --modules image,marketing,commerce,a7s

# 3. 后期按需增量扩展模块（保留已自定义的 src/routes/index.tsx）
pnpm create:starter --target ../my-product --add <module_name>
```

---

## 四、选型对照（何时用 a7S Builder vs GeFeiSites）
- **选 GeFeiSites（配合 `webhub` Git 同步）**：追求极速批量上站、轻量内容/前端工具站、统一引擎体检与快速 SEO 验证。
- **选 a7S Builder**：需要重度全栈自定义、Cloudflare Workers/D1/R2 自主掌控、多渠道支付（含 Dodo/Waffo 备选）或对外提供 `/mcp` 服务的 AI SaaS 产品。
