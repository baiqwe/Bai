---
title: AI 做页面防错位与去 AI 感指南：官方 Pro 模板 + AI 设计 Skill 姿势
created: 2026-12-03
updated: 2026-12-06
last_verified: 2026-12-06
category: 独立站与建站 / 建站开发与前端 / AI UI 设计
cross_refs:
  - 02-ai-craft/playbooks/ui-design-with-ai.md
  - 03-site-building/03-product-and-frontend/templates-and-frameworks/pro-templates-selection.md
  - 03-site-building/03-product-and-frontend/ai-ui-design/ui-ux-live-audit/README.md
tags: [前端UI, Pro模板, AI设计Skill, 去AI感, 建站规范]
source: 主人会话直接沉淀 + 2026-12-06 全站 UI/UX 体检补充上游仓库来源
---

# AI 做页面防错位与去 AI 感指南：官方 Pro 模板 + AI 设计 Skill 姿势

> 核心心法：让 AI 做页面或 Demo 时，**不要从零拼基础组件，也不要靠手写长篇视觉规范**——用「官方 Pro 模板」兜底 80% 布局结构，用「现成 AI 设计 Skill」完成美学定调、去 AI 感打磨与细节走查。

## 一、直接用成熟 UI 体系的「官方 Pro 模板」（解决 80% 结构与比例问题）

| 体系 | 核心能力与优势 | 适用场景 |
|---|---|---|
| **Ant Design Pro** (`@ant-design/pro-components`) | 内置 `ProLayout`、`PageContainer`、`ProCard`、`ProTable`；顶栏按钮尺寸、侧栏空间切换器防挤压、内容区流式铺满、响应式断点开箱即用 | 中后台系统、SaaS 控制台、数据管理面板 |
| **字节 Arco Design Pro** | 企业级设计体系完整、视觉克制现代 | 国内 SaaS / B 端控制台替代方案 |
| **腾讯 TDesign Starter** | 开箱即用多端 Starter 模板、规范统一 | 微信生态 / B 端项目替代方案 |
| **shadcn/ui Blocks（Dashboard 模板）** | Tailwind 生态最主流、源码可控、极适合 AI 生成与二次魔改 | **出海独立站 / 工具站 / 现代 AI 产品** |

## 二、直接调用现成的 AI 设计 Skill（替代手写长篇规范）

| 阶段 | 推荐 Skill（上游来源） | 核心作用 | 本机实测状态（2026-12-06） |
|---|---|---|---|
| **定基调** | `ui-ux-pro-max`（`nextlevelbuilder/ui-ux-pro-max-skill`） | 内置行业配色、Google Fonts 字体搭配与 140+ 条 UX 准则，新项目或老站重定视觉基调 | ⚠️ **待补装**（当前 VPS 未检测到） |
| **去 AI 感 / 精修** | `impeccable`（`pbakaus/impeccable`） / `design-taste-frontend`（`Leonxlnx/taste-skill`） | 生成后打磨：OKLCH 色彩策略、专杀粉紫渐变/胶囊汤/横向溢出、调整视觉密度与留白方差 | ⚠️ **待补装**（当前 VPS 未检测到） |
| **严苛走查** | `apple-design`（`dickwu/apple-design-skill` / `emilkowalski/skills`） | 将 Apple HIG 落地为 Web 硬指标（`>=44×44px` 触控靶面、`>=16px` 防 iOS 缩放、4.5:1 对比度、微交互反馈） | ⚠️ **待补装**（当前 VPS 未检测到） |
| **现有可用主力** | `frontend-design` | 刻意视觉方向、排版与去模板化 UI 设计指导 | ✅ **已安装**（`02-ai-craft/skills/frontend-and-design/frontend-design`） |
| **现有设计参考库** | `awesome-design-md` | 120+ 顶级品牌（Apple/Linear/Stripe/Vercel/Notion 等）真实 `DESIGN.md` Token 库 | ✅ **已安装**（`02-ai-craft/skills/frontend-and-design/awesome-design-md`） |

## 三、站群上线前后的实机 UI/UX 体检闭环
- 完整的「零伤 SEO 文案（四不动、四可改）」双端实机计算样式体检方法论、7 站 6 大高跳出率共性病灶清单及 Playwright 自动化巡检脚本，见：[`ui-ux-live-audit/README.md`](./ui-ux-live-audit/README.md)。
