---
title: GeFeiSites 全站 Git 主仓库双向同步脚本与标准目录规范（WebHub）
created: 2026-12-06
updated: 2026-12-06
last_verified: 2026-12-06
category: 独立站与建站 / 基础设施与爬虫 / 运维部署
tags: [GeFeiSites, WebHub, Git双向同步, 防覆盖, 站群管理, 纯标准库]
cross_refs:
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-legacy-migration-playbook.md
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/infra-notes.md
  - 01-bootstrap/rules/website-change-rules.md
source: langostino 会话（github.com/baiqwe/webhub@0dad4db）
---

# GeFeiSites 全站 Git 主仓库双向同步脚本与标准目录规范（WebHub）

> 对应主仓库：`https://github.com/baiqwe/webhub`（commit `0dad4db`）。纯 Python 标准库实现，不依赖第三方包，可直接作为多站协同主仓库底座复用。

---

## 一、核心设计原则与工程亮点

1. **Git 主仓库单一真源（SSOT）**：所有站点内容（主题模板、样式/脚本、页面、工具源码、游戏、题库公共存储、静态素材）统一归档在 `sites/<域名>/`，与 GeFeiSites 引擎程序仓库彻底解耦。
2. **单页面单 `.md` 格式**：每页一个 Markdown 文件，顶部以 `---\n{JSON}\n---\n` 存标题、描述、路由与状态，下方存正文（首页映射为 `pages/index.md`），天然适配 Git Diff 与多 Agent 协同审阅。
3. **迁移站静态资源兜底拉取**：对尚未切流或处于迁移态的站点，`pull_sites.py` 通过签名 `preview` URL 兜底抓取静态资源，避免直接抓线上老域名导致漏图或抓错资源。
4. **防覆盖锁（`.sync_snapshot.json`）**：`push_site.py` 推送前强制比对引擎当前指纹与本地 `.sync_snapshot.json`——一旦检测到外部 AI（如哥飞 SEO Agent 或后台手动编辑）改动过引擎内容，**立刻阻断推送并报错提示先执行 `pull_sites.py`**，杜绝静默覆盖。
5. **安全发布边界**：推送后自动执行 `preview`（生成 1 小时预览链接）+ `check`（语法/SEO 体检），**默认绝不自动 `publish`**；仅在站长审阅预览明确批准后，才带 `--publish --note "..."` 上线。
6. **密钥零入库**：MCP 令牌统一从环境变量 `GFS_MCP_TOKEN` 或本地被忽略的 `.env` 读取（模板见 [`.env.example`](./.env.example)）。

---

## 二、标准目录结构与已同步脚本

本目录已完整同步 3 个纯标准库核心脚本（[`scripts/`](./scripts/)）：

| 文件 | 职责 |
|---|---|
| [`scripts/gfs_client.py`](./scripts/gfs_client.py) | GeFeiSites MCP JSON-RPC 客户端、`.env` 读取与单页 `JSON Frontmatter + Markdown` 编解码器 |
| [`scripts/pull_sites.py`](./scripts/pull_sites.py) | 从引擎拉取单站或全站内容（含迁移站签名 preview URL 资源兜底）并更新 `.sync_snapshot.json` |
| [`scripts/push_site.py`](./scripts/push_site.py) | 冲突防覆盖校验 → 增量推送（`theme_put` / `page_upsert` / `site_tool_put` / `data_put` / `asset_put`）→ 自动 `preview` + `check` → 可选 `--publish` |
| [`.env.example`](./.env.example) | `GFS_MCP_URL` 与 `GFS_MCP_TOKEN` 占位符模板 |

```text
webhub/
├── README.md
├── .env.example
├── shared/                       # 多站共用文档与辅助资产
├── scripts/{gfs_client.py, pull_sites.py, push_site.py}
└── sites/<域名>/
    ├── site.json                 # 基础设置、简报与 301 跳转清单
    ├── .sync_snapshot.json       # 上次同步内容指纹（防覆盖检测）
    ├── theme/                    # *.html / style.css / script.js
    ├── pages/                    # 单页单 .md（JSON 头 + Markdown 正文）
    ├── tools/                    # tool.json / tool.html / tool.css / tool.js
    ├── games/                    # 自建/嵌入游戏源码与配置
    ├── data/                     # 公共存储集合 JSON
    └── assets/                   # 图标、分享图、插图与 manifest.json
```

---

## 三、标准操作流程（Pull → Edit → Push & Check → Approve & Publish）

```bash
# 0. 本机一次性配置令牌（.env 不入库）
cp .env.example .env

# 1. 开工前先拉取引擎最新改动，防止覆盖外部 AI 编辑
python3 scripts/pull_sites.py --site <域名>   # 或不加参数拉取全部站点

# 2. 修改 sites/<域名>/ 后推送到引擎草稿 + 生成预览 + 全站体检
python3 scripts/push_site.py --site <域名>

# 3. 站长看预览明确同意后，再执行正式发布并提交 GitHub
python3 scripts/push_site.py --site <域名> --publish --note "说明本次改动"
git add -A && git commit -m "Sync updates for <域名>" && git push
```

## 四、WebHub 已接入的 7 站矩阵（2026-12-06）
- 运营中：`wingdingstranslator.org`、`dailyperception.com`、`magi2kit.com`、`fusestash.com`
- 迁移中：`anygridmaker.com`、`randomobject.co`、`adoptmefont.com`
