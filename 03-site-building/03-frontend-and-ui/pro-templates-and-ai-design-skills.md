---
title: AI 做页面防错位与去 AI 感指南：官方 Pro 模板 + AI 设计 Skill 姿势
date: 2026-12-03
category: 独立站与建站 / 前端架构与 UI 设计
cross_refs:
  - 02-ai-craft/playbooks/ui-design-with-ai.md
tags: [前端UI, Pro模板, AI设计Skill, 去AI感, 建站规范]
source: 主人会话直接沉淀
---

# AI 做页面防错位与去 AI 感指南：官方 Pro 模板 + AI 设计 Skill 姿势

> 核心心法：让 AI 做页面或 Demo 时，**不要从零拼基础组件，也不要靠手写长篇视觉规范**——用「官方 Pro 模板」兜底 80% 的布局结构，用「现成 AI 设计 Skill」完成美学定调、去 AI 感打磨与细节走查。

## 一、直接用成熟 UI 体系的「官方 Pro 模板」（解决 80% 的结构与比例问题）

不要只让 AI 调用基础组件库（如裸 Button / Card）自己硬拼布局，而是直接基于配套的 **ProLayout / Starter 模板** 开发：

| 体系 | 核心能力与优势 | 适用场景 |
|---|---|---|
| **Ant Design Pro** (`@ant-design/pro-components`) | 内置 `ProLayout`、`PageContainer`、`ProCard`、`ProTable`；顶栏按钮尺寸、侧栏空间切换器防挤压、内容区流式铺满、响应式断点全部开箱即用、不轻易错位 | 中后台系统、SaaS 控制台、数据管理面板 |
| **字节 Arco Design Pro** | 企业级设计体系完整、视觉克制现代 | 国内 SaaS / B 端控制台替代方案 |
| **腾讯 TDesign Starter** | 开箱即用多端 Starter 模板、规范统一 | 微信生态 / B 端项目替代方案 |
| **shadcn/ui Blocks（Dashboard 模板）** | Tailwind 生态最主流、源码完全可控、极适合 AI 直接生成与二次魔改 | **出海独立站 / 工具站 / 现代 AI 产品（强烈契合出海站群）** |

## 二、直接调用现成的 AI 设计 Skill（替代手写长篇规范）

以后让 AI 做页面或 Demo 时，不必每次手写大段视觉要求，直接按阶段点名调用对应设计 Skill：

| 阶段 | 推荐 Skill | 核心作用 | 本机环境实测状态（2026-12-03） |
|---|---|---|---|
| **定基调** | `ui-ux-pro-max` | 内置多种成熟行业配色、字体搭配与 140+ 条 UX 准则，新项目起步定调 | ⚠️ **待补装**（当前环境未检测到） |
| **去 AI 感 / 精修** | `impeccable` / `design-taste-frontend` | 专门消除“AI 模板感”、修正比例失调、检查视觉层级与留白 | ⚠️ **待补装**（当前环境未检测到） |
| **严苛走查** | `apple-design` | 以 Apple HIG 标准做可访问性、对比度与交互走查 | ⚠️ **待补装**（当前环境未检测到） |
| **本机现有可用替代** | `frontend-design` | 刻意视觉方向、排版与去模板化前端 UI 设计指导 | ✅ **已安装**（`02-ai-craft/skills/frontend-and-design/frontend-design`） |
| **本机现有参考库** | `awesome-design-md` | 120+ 顶级品牌（Stripe/Apple/Tesla/Notion 等）真实 `DESIGN.md` 参考 | ✅ **已安装**（`02-ai-craft/skills/frontend-and-design/awesome-design-md`） |

> 💡 **沉淀核对提示**：本次归档时已扫描本机全部 34 个 Skill，确认 `ui-ux-pro-max`、`impeccable`、`design-taste-frontend`、`apple-design` 目前在当前 Orca VPS 上**尚未安装**（可能位于你另一台电脑或另一套 Agent 环境中）。后续补装到共享 skills 目录后，我会自动同步进 `02-ai-craft/skills/frontend-and-design/` 并更新上表状态。
