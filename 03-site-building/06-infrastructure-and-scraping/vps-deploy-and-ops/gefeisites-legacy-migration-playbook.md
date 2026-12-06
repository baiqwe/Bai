---
title: GeFeiSites 老站迁入与零 SEO 风险验收指南（Next.js / TanStack / 静态回写）
created: 2026-12-06
updated: 2026-12-06
last_verified: 2026-12-06
category: 独立站与建站 / 基础设施与爬虫 / 运维部署
tags: [GeFeiSites, 老站迁移, Next.js, TanStack, esbuild, Preact, 静态导出, SEO零风险]
cross_refs:
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-git-sync/README.md
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/infra-notes.md
  - 03-site-building/04-seo-and-backlinks/on-page-and-technical-seo/safe-longtail-expansion-for-ranking-sites.md
source: Hermes 迁移 arf/object/gridmaker 任务 (baiqwe/webs@7ff7d13) + langostino 多站迁移验收实践
---

# GeFeiSites 老站迁入与零 SEO 风险验收指南

> 沉淀自 Next.js / TanStack 老站迁入 GeFeiSites 哥飞引擎（`github.com/baiqwe/webs` 提交 `7ff7d13`）及多站切流验收的完整工程方案与避坑红线，可直接复用于后续所有老站迁入与备份导出。

---

## 一、工程化迁移与双轨备份架构（`baiqwe/webs` 工作流）

核心思路：**以 GitHub 私有仓库 `baiqwe/webs` 为单一内容真源（Single Source of Truth）**，引擎负责预览、体检与线上发布；同时保留「组件复用打包」与「随时脱离引擎独立静态构建」两条能力线。

### 1. 复用原 Next.js / TanStack React 组件（`esbuild + Preact`）
- **参考实现**：`github.com/baiqwe/webs` → `scripts/migrate-sites/`（`build.mjs` + `package.json`）。
- **做法**：
  - 使用 `esbuild`（`bundle: true, minify: true, jsx: 'automatic', jsxImportSource: 'preact'`）将原 React/Next.js/TanStack 交互组件打包为单文件 JS（配合 `preact` 轻量运行时，依赖仅需 `preact`、`clsx`、`tailwind-merge`、`lucide-react` / `@tabler/icons-react` / `@radix-ui/react-slot` 等）；
  - 用轻量 shim 文件（如 `image.jsx`、`link.jsx`、`navigation.js`、`script.jsx`）通过 esbuild `alias` 替换 `next/image`、`next/link`、`next/navigation` 等框架耦合依赖，实现原交互逻辑几乎零重写迁入哥飞引擎 `theme/script.js` 与 `pages/*.md`。

### 2. GitHub 同步与内容回写（`scripts/sync.py`）
- 本地通过环境变量 `GEFEISITES_MCP_TOKEN` 鉴权（`.env` 已 Git 忽略，绝不入库）。
- 标准闭环：
  1. `python3 scripts/sync.py pull [域名]`：拉取模板、页面（`pages/*.md`，首页 `_root.md`）、公共存储 `data/`、游戏/工具、素材 `assets/`，写入指纹 `.sync.json`。
  2. 修改仓库内容后先跑 `python3 scripts/sync.py diff <域名>` 检查差异。
  3. 先 `git commit && git push` 保存版本，再跑 `python3 scripts/sync.py push <域名> --apply` 写入引擎草稿（**注意**：`data/` 公共存储写入后立即生效，需提前确认）。
  4. 预览与体检全绿并经站长明确批准后，再单独执行发布（脚本本身不触发发布）。

### 3. 从引擎快照生成可独立部署的静态站（`scripts/build_static.py`）
- **参考实现**：`github.com/baiqwe/webs` → `scripts/build_static.py`（已验证用于 `adoptmefont.com`、`randomobject.co`、`anygridmaker.com`）。
- **做法**：直接读取 `sites/<域名>/` 下的 `public-settings.json`、`theme/{layout.html,page.html,style.css,script.js}`、`assets/` 与 `pages/*.md`，渲染所有 `status == "ready"` 的页面到 `<route>/index.html`，并自动生成 `sitemap.xml`（跳过 `noindex` 页）、`ads.txt` 与 `robots.txt`，保证任何迁移站随时可脱离引擎独立部署到任意静态托管平台。

---

## 二、老站迁移（`migrate=true`, `building` 状态）零 SEO 风险准则

1. **切流前全量 Sitemap 路由核对（必须零缺失）**：
   - 先拉取线上原站实时 `sitemap.xml` 的全部 URL，全量跑 `redirect_check`，强制验收 **`missing=0`、`problems=0`** 后才允许切流。
2. **切忌在迁移切流的同时改动 TDH / H1**：
   - 当引擎体检报 `title_long` 或 `desc_short` 等提示时，**务必先对比线上原站真实的 `<title>` / `<meta description>`**；
   - 如果原站线上本就如此，迁移阶段**保持原样，切勿顺手改 TDH / H1**——避免「域名切流 + 标题改动」双重变量叠加导致排名震荡或掉词。

---

## 三、原始 HTML / Next.js 迁入站常见体检消警技巧

| 告警 / 问题现象 | 根因 | 最小改动修复方案 |
|---|---|---|
| **`legal_missing` 告警**（但站点实际已有 `/privacy`、`/terms` 页面） | 迁入时法律页被标记为 `kind=page` | 仅将对应页面元数据改为 **`kind=legal`**，同时**保留 `template=page.html`**，即可零视觉改动直接过检 |
| **暗色模式黑底黑字（对比度 1.1:1 告警）** | Next.js 默认模板常残留 `@media (prefers-color-scheme:dark){:root{--background:#0a0a0a;--foreground:#171717}}`，迁入后未配套暗色文字色导致真可读性 Bug | 将暗色媒体查询中的 CSS 变量对齐浅色主题变量（或补齐完整高对比度暗色配色），直接消除告警并修复真实体验缺陷 |
