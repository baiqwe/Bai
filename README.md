# Bai — 个人 AI 能力资产库 & LLM-Wiki 知识引擎

> 把你的 **Skills、MCP、搜词雷达、爬虫脚本、外链池、建站实战经验、个人偏好与交互文档** 全部沉淀到自己名下；并且自带可迁移 Skill（[`bai-knowledge-curator`](./01-bootstrap/skills/bai-knowledge-curator/SKILL.md)），**把本仓库地址交给任何新 Agent，它都能一键继承你的全部环境并自动启用 LLM-Wiki 防重复沉淀能力**。

## ⚡ 给任何新 Agent 的一句话指令（复制即用）
```text
请读取我的个人 AI 资产库 https://github.com/baiqwe/Bai：
1. 先阅读 README.md、01-bootstrap/AGENT_BOOTSTRAP.md 和 00-profile/owner-profile.md，了解我的画像与交付偏好；
2. 加载 01-bootstrap/skills/bai-knowledge-curator/SKILL.md，启用「新 Agent 初始化 + LLM-Wiki 去重融合沉淀」能力；
3. 对照 02-ai-craft/skills/INDEX.md 与 02-ai-craft/mcp/README.md，告诉我当前环境缺哪些能力以及如何补齐。
```

## 核心入口

| 我想找 | 去哪里 |
| --- | --- |
| Agent 启动与规则 | [启动总纲](./01-bootstrap/AGENT_BOOTSTRAP.md) · [全局规则](./01-bootstrap/rules/global-rules.md) · [网站改动规则](./01-bootstrap/rules/website-change-rules.md) |
| 建站项目资料 | [建站资料导航](./03-site-building/README.md) |
| 技能和工具 | [技能清单](./02-ai-craft/skills/INDEX.md) · [MCP 配置指南](./02-ai-craft/mcp/README.md) |
| 全部目录和主题 | [目录树](./TREE.md) · [主题索引](./WIKI_INDEX.md) |

- 🧠 **核心能力 Skill（可迁移）**：[`01-bootstrap/skills/bai-knowledge-curator/SKILL.md`](./01-bootstrap/skills/bai-knowledge-curator/SKILL.md)（内含 LLM-Wiki 查重脚本 `wiki_dedup_check.py` 与安全脱敏脚本 `sanitize_check.py`）
- 🚀 **新 Agent 启动总纲**：[`01-bootstrap/AGENT_BOOTSTRAP.md`](./01-bootstrap/AGENT_BOOTSTRAP.md)
- 📚 **LLM-Wiki 权威主题总表**：[`WIKI_INDEX.md`](./WIKI_INDEX.md)（入库前先查重，同类原地融合，绝不重复累加）
- 🌳 **全库精细记录树**：[`TREE.md`](./TREE.md)
- 🧩 **全部 40 个 Skills 清单**：[`02-ai-craft/skills/INDEX.md`](./02-ai-craft/skills/INDEX.md)
- 🏗️ **出海独立站 6 阶段全链路**：[`03-site-building/README.md`](./03-site-building/README.md)
- 📥 **待确定区（分诊缓冲池）**：[`99-inbox-triage/PENDING.md`](./99-inbox-triage/PENDING.md)

## 当前资产概览（2026-12-14）
| 维度 | 内容规模 | 位置 |
|---|---|---|
| **Skills** | 40 个（含本库自研 `bai-knowledge-curator`、新词雷达 V2 与写作/图表套件，按 5 大场景细分） | `02-ai-craft/skills/` |
| **MCP 模板** | 2 个（`gefeisites`、`scrapling`，全脱敏） | `02-ai-craft/mcp/` |
| **搜词雷达 & 审核代码** | `keyword_radar` + `new-term-radar` + `new-term-radar-v2` + `easystarter/trends` + `keyword-lab` + 51词根 + 26维评分卡 | `03-site-building/01-keyword-discovery/` |
| **爬虫与采集底座** | Scrapling 架构指南 + 303站 Sitemap 监控源码 + Google Sheets 同步脚本 + WebHub 全站 Git 双向同步 | `03-site-building/06-infrastructure-and-scraping/` |
| **外链资产** | 605+ 外链目录池 CSV + Cubox 外链合集 + Playwright 自动外链脚本 + 10 份审计报表 | `03-site-building/04-seo-and-backlinks/` |
| **LLM-Wiki 权威页** | 52 篇结构化知识页（防重复累加 + 双向交叉引用） | [`WIKI_INDEX.md`](./WIKI_INDEX.md) |

## 安全红线
所有入库与提交均须通过 `sanitize_check.py` 扫描，**绝不提交任何真实 API Key、Token、Cookie、私钥或个人隐私凭证**。
