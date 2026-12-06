---
title: GeFeiSites 站群零伤 SEO 文案 UI/UX 实机体检方法论与 7 站共性避坑指南
created: 2026-12-06
updated: 2026-12-06
last_verified: 2026-12-06
category: 独立站与建站 / 建站开发与前端 / AI UI 设计
tags: [UI/UX体检, 零伤SEO, Playwright审计, AppleHIG, 降跳出率, GeFeiSites]
cross_refs:
  - 03-site-building/03-product-and-frontend/ai-ui-design/pro-templates-and-ai-design-skills.md
  - 01-bootstrap/rules/website-change-rules.md
  - 03-site-building/04-seo-and-backlinks/on-page-and-technical-seo/safe-longtail-expansion-for-ranking-sites.md
  - 03-site-building/05-operations-and-monetization/analytics-and-gsc/README.md
source: langostino 会话 GeFeiSites 7 站实机 UI/UX 全站体检任务（2026-12-06）
---

# GeFeiSites 站群零伤 SEO 文案 UI/UX 实机体检方法论与 7 站共性避坑指南

> 提炼自 GeFeiSites 全部 7 个站（17 个核心页面 × 桌面 `1440×900` & 手机 `390×844` 双视口实机计算样式扫描 + PVUV 30 天真实漏斗交叉验证）的实战体检体系与可复用自动化脚本。

---

## 一、核心铁律：零伤 SEO 文案契约（「四不动、四可改」）

所有针对存量站与迁移站的 UI/UX 改造，必须与 [`01-bootstrap/rules/website-change-rules.md`](../../../../01-bootstrap/rules/website-change-rules.md) 对齐，严守：

- **四不动（L0 锁定，绝不触碰）**：
  1. `<title>` 与 `<meta name="description">`；
  2. `<h1>`~`<h3>` 标题词句与正文段落关键词密度；
  3. 既有 URL 路径、`canonical` 与 `hreflang`；
  4. JSON-LD 结构化数据（`SoftwareApplication` / `FAQPage` 等）。
- **四可改（纯体验升级安全区）**：
  1. 模板壳层（`layout.html` / `tool.html` / `daily.html` 等）；
  2. CSS 设计系统 Token、对比度、字号阶梯与响应式网格；
  3. 首屏折叠线上的工具区与 CTA 视觉层级排序；
  4. 纯前端交互脚本（`script.js` / `site_tool_put` 交互状态、防误触与启动门控）。

---

## 二、四维实机体检闭环

| 维度 | 工具 / 能力 | 核查重点 |
|---|---|---|
| **1. 双端计算样式扫描** | [`scripts/ui_ux_audit.mjs`](./scripts/ui_ux_audit.mjs)（Playwright `1440×900` + `390×844`） | 横向溢出 `scrollWidth > vw`、Alpha 混合后真实 WCAG 对比度（普通 `>=4.5:1` / 大字 `>=3.0:1`）、`<44×44px` 触控靶面、`<16px` iOS 缩放陷阱、`>780px` 过宽行长、破损图片、首屏工具位置与控制台报错 |
| **2. 真实行为漏斗定位** | `gefeisites` MCP `pvuv_report` | 用 30 天跳出率（如 `86%~90%`）与中位停留时长（如 `3.4s~3.6s`）交叉验证哪一处首屏设计缺陷正在直接赶走访客 |
| **3. 设计美学与反 AI 味** | `frontend-design` + `awesome-design-md`（+ 待补装 `impeccable` / `design-taste-frontend`） | 清除粉紫渐变 AI 味、胶囊汤（Pill Soup）、裸露工程词（`INTERNAL LINKS`）、超宽正文行长（应收敛至 `65~72ch`），一页只打磨一个题材专属记忆点 |
| **4. Apple HIG 交互底线** | `awesome-design-md` (`apple/DESIGN.md`) + `seo-audit` / `adsense-site-auditor` | 触控热区 `>=44×44px`、移动端输入 `>=16px`、清晰 `:focus-visible`、不遮挡首屏工具且不破坏 AdSense/SEO 合规 |

---

## 三、7 站实测总结：6 大高频高跳出率共性病灶（必查清单）

1. **移动端横向撑爆视口 / 顶栏崩坏（5/7 站中招）**
   - 未折叠的多项顶栏、宽卡片、定价宽表把 `390px` 手机视口撑爆至 `461px~746px`；
   - 迁移站把桌面导航简单写 `hidden lg:flex` 却未补移动端抽屉/汉堡菜单，导致手机顶栏变成一条空白白条或主分类直接消失。
2. **首屏主工具被「挤下去、挡住、引走、或自动闪完」（86%~90% 跳出率头号元凶）**
   - **自动闪视陷阱**：互动测试类站点首屏在加载瞬间就自动开始 `1.25s` 闪现倒计时，访客刚看完标题题面已消失（中位停留跌至 `3.6s`）→ **必须加显式 `Ready / Start` 启动门控**；
   - **主 CTA 喧宾夺主 / 外跳流失**：首屏最醒目实心按钮把访客导离主工具（甚至导去站外或法务页）；
   - **移动端模块顺序倒置**：把长库存表/长说明排在核心画布或滑块前面（导致工具掉到 `y > 900px` 首屏外，点示例无首屏反馈）；
   - **无关表单污染**：如 `Text-to-Video` 模式下仍暴露 `Required for I2V` 必填框，制造认知摩擦；
   - **巨型 Cookie 浮层遮挡**：手机端底部 `220px` 毛玻璃弹窗盖住全部首屏卡片。
3. **iOS Safari `<16px` 输入框自动放大陷阱（5/7 站中招）**
   - `input` / `select` / `textarea` 计算字号 `<16px`（常见 `12px~15px`）会在 iPhone 点击输入时强制放大整个页面 → **移动端文本类表单控件一律 `font-size >= 16px`**。
4. **触控热区严重低于 Apple HIG `44×44px` 标准（7/7 站普遍存在）**
   - 复制按钮（`36px`）、重置图标（`32×32px`）、原生 `<summary>`（`24px`）、语言胶囊（`29px`）过小且拥挤 → 交互控件视觉可精致，但点击热区须达 `>=44×44px`。
5. **AI 模板味（AI Slop）与排版比例失调**
   - 裸露工程词（如 `INTERNAL LINKS`）、廉价粉紫蓝渐变 Logo、不可点装饰胶囊堆砌（Pill Soup）、小标题负字距粘连、正文行宽高达 `928px~1232px`（黄金阅读宽度应控制在 `65~72ch`）。
6. **硬核渲染与按钮样式细节缺陷**
   - 花体转换器误映射未分配 Unicode 码位导致页面直接渲染 `[01D4C4]` 乱码方框（Tofu）；
   - 桌面端预设 Tab 标签过窄被截断、相邻 Tab 不可见；
   - 主按钮继承全局 `<a>` 下划线或 `:hover` 变浅色文字；
   - 归档/每日挑战写死过期死链日期。

---

## 四、站群 UI/UX 分批施工策略

1. **第一批（先救已有真实流量的线上站，直接降跳出率）**：优先处理跳出率高、停留短的线上工具站；全量改动限定在 `style.css` / `script.js` / `site_tool_put` / 模板壳层，**零触碰 `page_upsert` 里的 TDH 与正文**；首页核心交互改造可配合引擎 `experiment_create` 跑 A/B 实验验证留存提升。
2. **第二批（趁 DNS 切流前把 `migration.state: "building"` 老站一次打磨到位）**：在切流前把移动端空白顶栏、横向溢出、Unicode 乱码方框、Cookie 遮挡与 AI 模板感一次性清零，保证上线第一天即精品站。

---

## 五、可复用自动化体检脚本用法

本目录已收录脱敏并参数化重构的 Playwright 双端体检脚本：[`scripts/ui_ux_audit.mjs`](./scripts/ui_ux_audit.mjs)（示例清单见 [`scripts/targets.example.json`](./scripts/targets.example.json)）。

```bash
# 1. 复制目标清单并填入要巡检的正式 URL 或临时预览 URL（不要把带签名的临时 preview URL 提交到仓库）
cp scripts/targets.example.json /tmp/audit-targets.json

# 2. 执行双端（1440×900 + 390×844）计算样式扫描 + 首屏截图
node scripts/ui_ux_audit.mjs \
  --targets /tmp/audit-targets.json \
  --out /tmp/ui-ux-audit-out

# 若 Playwright 安装在指定项目目录，可通过环境变量或参数传入 package.json 路径：
PLAYWRIGHT_PKG_JSON=/path/to/package.json node scripts/ui_ux_audit.mjs --targets /tmp/audit-targets.json --out /tmp/ui-ux-audit-out
```

输出产物：
- `<out>/ui_ux_audit_results.json`：每页双端的横向溢出、低对比度明细、小热区、iOS 缩放输入框、过宽行长、无标签按钮、破损图片、首屏工具坐标与控制台报错；
- `<out>/screenshots/*.png`：桌面首屏、桌面中段与手机首屏截图，便于直观肉眼复核。
