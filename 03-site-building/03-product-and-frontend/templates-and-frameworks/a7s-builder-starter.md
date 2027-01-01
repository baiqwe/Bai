---
title: a7S Builder：Cloudflare 原生 AI/重交互独立站开源建站基座调研与用法（含 1.8.0 实测）
created: 2026-12-15
updated: 2027-01-01
last_verified: 2027-01-01
category: 独立站与建站 / 建站开发与前端 / 模板与框架
tags: [a7S-Builder, Cloudflare, TanStack-Start, AI-SaaS基座, Local-First, 8语国际化]
cross_refs:
  - 03-site-building/03-product-and-frontend/core-features-and-tools/local-first-interactive-tool-stack.md
  - 03-site-building/03-product-and-frontend/templates-and-frameworks/pro-templates-selection.md
  - 03-site-building/05-operations-and-monetization/payment-and-saas/README.md
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-legacy-migration-playbook.md
source: butterflyray 会话调研 A7s-AI/a7s-builder；2027-01-01 作战全能机器人 A7s Builder 1.8.0 本地实查补充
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
| **前端与全栈框架** | **TanStack Start 1.170 / Router 1.171 + React 19.2.7 + TypeScript 5.9 + Vite 8.4 + Tailwind CSS 4.3.5**；1.8.0 已内置 `@base-ui/react`、`lucide-react`、`sonner` 与 **`gsap` 3.15** |
| **云基础设施（Cloudflare 原生）** | **Cloudflare Workers + D1 + R2**；**强制使用官方 `cf@1.0.0` CLI + `cloudflare.config.ts`，禁用 `wrangler`**；支持 `cf build` / `scripts/deploy.mjs` 边缘部署与 `bundle-budget` 包体积门禁 |
| **默认 AI 模型通道** | 文本模型走 **BF16.ai**；多模态生图 / 视频 / TTS 走 **EvoLink** |
| **积分与三渠道支付** | 内置 **D1 原子积分账本** + **Stripe / Dodo Payments / Waffo Pancake** 三渠道收款（覆盖一次性买断、订阅、积分包），附带完整 `playwright.commerce` 沙盒回归测试 |
| **增长、SEO 与开放能力** | 内置 **8 语国际化**、SSR 静态正文输出、Admin Agent MCP（可联动 GeFeiSites `a7s_read` / `a7s_edit`）、对外 **`/mcp`** 接口与 `pnpm growth` 自动改版能力 |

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

## 四、选型对照与重交互工具站落地要点
- **选 GeFeiSites（配合 `webhub` Git 同步）**：追求极速批量上站、轻量内容/前端工具站、统一引擎体检与快速 SEO 验证。
- **选 a7S Builder**：需要重度全栈自定义、Cloudflare Workers/D1/R2 自主掌控、多渠道一次性买断/订阅支付（Stripe/Dodo/Waffo）、或 Local-First 重交互工具站 / 对外提供 `/mcp` 服务的 SaaS 产品。
- **重交互工具站落地铁律（1.8.0 实测）**：重包（画布/导出/压缩）全部动态 `import()` 守住 `bundle-budget`；SEO 正文走 SSR、依赖 `window`/`IndexedDB` 的交互画布统一包进 `<ClientOnly>`；免费功能免登录直落本地 Dexie，一次性买断后提供离线可验证收据/License Key。完整前端交互选型清单（Dexie+Zundo+fflate / `@xyflow/react` / `@zumer/snapdom` / `mediabunny` / `docx`+`@react-pdf/renderer`）见 [`local-first-interactive-tool-stack.md`](../core-features-and-tools/local-first-interactive-tool-stack.md)。
