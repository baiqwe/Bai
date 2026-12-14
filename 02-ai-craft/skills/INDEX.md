# AI Skills 能力总清单（共 40 个）

> 更新日期：2026-12-14｜按 5 大业务场景精细分类，已去除嵌套 `.git`、缓存与超大演示媒体。包含本仓库自带的初始化与 LLM-Wiki 沉淀技能 [`bai-knowledge-curator`](./agents-and-ops/bai-knowledge-curator/)。

## 建站与 SEO 增长 (`site-and-seo/`, 8 个)

| Skill | 原来源 | 能力简介 | 仓库路径 |
|---|---|---|---|
| `adsense-site-auditor` | `global` | Audit websites for Google AdSense application readiness and ad-serving compliance. Use when checking whether a site is likely to satisfy AdSense eligibility, si | [`adsense-site-auditor`](./site-and-seo/adsense-site-auditor/) |
| `google-site-analytics` | `global` | Google Analytics and Search Console data analysis — traffic reports, user behavior, SEO performance, and actionable insights | [`google-site-analytics`](./site-and-seo/google-site-analytics/) |
| `keyword-auditor` | `workspace` | 独立站关键词审核 Agent（Keyword Auditor）。基于「5层 26维（0/3/5三档）+ 4条一票否决 + 固定四段交付物」评分卡对候选词做严格建站可行性审查。当用户要求“审核这批词、判断是否适合建站、跑26维评分卡、复核最弱占位者/可争席位/对手定价、迭代审核规则”时使用。 | [`keyword-auditor`](./site-and-seo/keyword-auditor/) |
| `keyword-discovery` | `workspace` | 独立站找词雷达 Agent（Keyword Discovery）。负责多源新词挖掘、高产站长集群追踪、51词根拓词、对标站出词与粗筛去噪，产出干净候选词池交给审核 Agent（keyword-auditor）。当用户要求“找词、跑找词雷达、扩词根、挖新词、看今天有什么新站词、迭代找词数据源”时使用。 | [`keyword-discovery`](./site-and-seo/keyword-discovery/) |
| `new-term-radar-v2` | `bot-data` | 全赛道新词监控雷达 V2（融合病毒视频特效热词 MakeViral.ai、大模型 Day-0 情报 TestingCatalog/fal.ai/OpenRouter、活跃博客评论外链池差集与 GoSailGlobal/new-term-radar 决策引擎），自动做 EMD 域名抢注快检并同步到 Google Shee | [`new-term-radar-v2`](./site-and-seo/new-term-radar-v2/) |
| `seo-audit` | `global` | When the user wants to audit, review, or diagnose SEO issues on their site. Also use when the user mentions "SEO audit," "technical SEO," "why am I not ranking, | [`seo-audit`](./site-and-seo/seo-audit/) |
| `seo-growth-pipeline` | `hermes` | End-to-end SEO site growth — mine keyword/trend data into buildable site decisions (harvest, dedupe, translate, competition scoring), then run the off-page half | [`seo-growth-pipeline`](./site-and-seo/seo-growth-pipeline/) |
| `site-keyword-research` | `global` | Research SEO keywords for existing websites and discover search demand for new tool sites. Use for 建站找词、竞品流量词、长尾词、新词挖掘, keyword difficulty, and content gaps. | [`site-keyword-research`](./site-and-seo/site-keyword-research/) |

## 前端架构与视觉设计 (`frontend-and-design/`, 4 个)

| Skill | 原来源 | 能力简介 | 仓库路径 |
|---|---|---|---|
| `awesome-design-md` | `global` | Design reference library — 120+ real-world DESIGN.md files from top brands (Stripe, Apple, Tesla, Notion, etc.) for design-inspiration-driven development | [`awesome-design-md`](./frontend-and-design/awesome-design-md/) |
| `frontend-design` | `global` | Guidance for distinctive, intentional visual design when building new UI or reshaping an existing one. Helps with aesthetic direction, typography, and making ch | [`frontend-design`](./frontend-and-design/frontend-design/) |
| `markdown-to-html` | `global` | Convert Markdown files to styled HTML — supports custom CSS themes, batch processing, and responsive layouts | [`markdown-to-html`](./frontend-and-design/markdown-to-html/) |
| `ppt-generator-pro` | `global` | - **Skill 名称**: ppt-generator-pro | [`ppt-generator-pro`](./frontend-and-design/ppt-generator-pro/) |

## 内容创作与自媒体 (`content-and-media/`, 14 个)

| Skill | 原来源 | 能力简介 | 仓库路径 |
|---|---|---|---|
| `baoyu-post-to-wechat` | `hermes` | Posts content to WeChat Official Account (微信公众号) via API or Chrome CDP. Supports article posting (文章) with HTML, markdown, or plain text input, and image-text p | [`baoyu-post-to-wechat`](./content-and-media/baoyu-post-to-wechat/) |
| `content-pipeline` | `global` | 内容生产和分发统一管线。素材收集→出稿→排版→封面→朋友圈文案→多平台转换→一键分发。涵盖公众号写作、小红书轮播图、即刻文案、播客音频、品牌视频、Chrome CDP 自动发布。 | [`content-pipeline`](./content-and-media/content-pipeline/) |
| `document-illustrator` | `global` | 为每个主题生成符合特定风格的配图。支持封面图生成和自定义图片比例。 使用场景：当用户需要为文档、文章、笔记生成配图时。 关键词：配图、插图、illustration、generate images、document images | [`document-illustrator`](./content-and-media/document-illustrator/) |
| `document-processing` | `hermes` | Extract text from PDFs/scans (pymupdf, marker-pdf, web_extract) and edit PDF text via nano-pdf CLI. | [`document-processing`](./content-and-media/document-processing/) |
| `humanizer-zh` | `global` | 基于维基百科的"AI 写作特征"综合指南。检测并修复以下模式：夸大的象征意义、 宣传性语言、以 -ing 结尾的肤浅分析、模糊的归因、破折号过度使用、三段式法则、 AI 词汇、否定式排比、过多的连接性短语。 | [`humanizer-zh`](./content-and-media/humanizer-zh/) |
| `khazix-writer` | `global` | name: khazix-writer | [`khazix-writer`](./content-and-media/khazix-writer/) |
| `lieflat-charts` | `hermes` | 一套模板驱动的数据可视化、PPT 演示与整页报告生成 skill，既能严格从 Lupi、Basics、Glance、Maps 与 Interactive gallery 的真实实现生成 HTML 图表，也能从 Presentation Mode 生成 HTML/PDF 演示，或从报告模板生成整页 HTML 报告；以 M | [`lieflat-charts`](./content-and-media/lieflat-charts/) |
| `lieflat-gongwen` | `hermes` | 基于真实公文全量统计的公文写作 skill。分公文族与党建族两族，覆盖调研报告/领导讲话/工作意见/经验材料/工作方案/经验总结六类公文族文体，加千字级党建/基层经验材料一类，提供可验收的数值参数、骨架公式、标题技法和自动化自检脚本。触发场景："写一篇调研报告""起草领导讲话""写份工作意见""写篇党建经验材料""把材 | [`lieflat-gongwen`](./content-and-media/lieflat-gongwen/) |
| `lieflat-less-ai-tone` | `hermes` | 三层去 AI 味：脚本检测出分级报告（A 机械改/B 建议改/C 只报告/X 已否决/F 指纹）+ 语义层判读（同义重命名/衔接连环/结论冒号/同构三连），先向用户交付专业、可读的改前报告，列出本篇指标、研究显著性、原文例句和具体改法；收到用户回复后按白名单规则改写，复测并生成前后对比报告（默认 Markdown，与文 | [`lieflat-less-ai-tone`](./content-and-media/lieflat-less-ai-tone/) |
| `media-content` | `hermes` | Extract, search, and transform media from online sources: YouTube transcripts, GIF search/download, audio/video content. | [`media-content`](./content-and-media/media-content/) |
| `video-wrapper` | `global` | 为访谈视频添加综艺特效（花字、卡片、人物条、章节标题等）。支持 4 种视觉主题，先分析字幕内容生成建议供用户审批，再渲染视频。 | [`video-wrapper`](./content-and-media/video-wrapper/) |
| `wechat-md-publisher-skill` | `global` | 发布 Markdown 文章到微信公众号，支持草稿管理、多主题、智能图片处理、自动封面图。推荐与 news-to-markdown-skill 配合使用实现一键转载（支持本地图片）。 | [`wechat-md-publisher-skill`](./content-and-media/wechat-md-publisher-skill/) |
| `writing-dna-skill` | `hermes` | 从至少 20 篇完整文章中蒸馏可复用的写作 DNA，分析语言、文章结构、选题逻辑、素材策略、认知框架和视觉风格，并生成 Writing-DNA.md；按该 DNA 写作时会读取全部蒸馏产物和 5 篇相关原文。用于中英文作者、账号、品牌或出版物的风格分析与一致性写作。 Distill reusable Writing D | [`writing-dna-skill`](./content-and-media/writing-dna-skill/) |
| `youtube-clipper` | `global` | 用户选择片段后自动剪辑、翻译字幕为中英双语、烧录字幕到视频，并生成总结文案。 使用场景：当用户需要剪辑 YouTube 视频、生成短视频片段、制作双语字幕版本时。 关键词：视频剪辑、YouTube、字幕翻译、双语字幕、视频下载、clip video | [`youtube-clipper`](./content-and-media/youtube-clipper/) |

## 深度调研与数据采集 (`research-and-scraping/`, 5 个)

| Skill | 原来源 | 能力简介 | 仓库路径 |
|---|---|---|---|
| `browser-act` | `global` | Browser automation CLI for AI agents. NEVER run browser-act commands directly via Bash — always invoke this skill first. Use browser-act when a user mentions it | [`browser-act`](./research-and-scraping/browser-act/) |
| `cubox` | `global` | Cubox CLI is a callable personal reading memory system that enables you to search, read, and use saved content, perform semantic (RAG-based) queries, access art | [`cubox`](./research-and-scraping/cubox/) |
| `hv-analysis` | `global` | 当用户想要系统性研究一个产品、公司、概念、技术或人物时使用。核心是双轴分析：纵轴追踪从诞生到当下的完整生命历程（以叙事故事呈现），横轴在当下时间截面上与竞品/同类进行系统性横向对比，最后交叉两条轴产出独到洞察。最终产出一份排版精美的PDF研究报告。 触发词包括但不限于：横纵分析、研究一下、帮我分析、深度研究、做个研究、 | [`hv-analysis`](./research-and-scraping/hv-analysis/) |
| `last30days` | `global` | Research what people actually say about any topic in the last 30 days. Pulls posts and engagement from Reddit, X, YouTube, TikTok, Hacker News, Polymarket, GitH | [`last30days`](./research-and-scraping/last30days/) |
| `scrapling-official` | `bot-data` | Scrape web pages using Scrapling with HTTP requests, stealth browsers, JavaScript rendering, browser actions, API response capture, concurrent spiders, and adap | [`scrapling-official`](./research-and-scraping/scrapling-official/) |

## Agent 编排与系统运维 (`agents-and-ops/`, 9 个)

| Skill | 原来源 | 能力简介 | 仓库路径 |
|---|---|---|---|
| `autonomous-ai-agents` | `hermes` | Delegate coding tasks to autonomous AI coding agents — Claude Code, OpenAI Codex CLI, OpenCode, and Google Antigravity CLI — via print mode, interactive TUI, or | [`autonomous-ai-agents`](./agents-and-ops/autonomous-ai-agents/) |
| `bai-knowledge-curator` | `curator` | 全局规则、Skills/MCP 能力与知识树时触发；也用于在会话产出新文档、富文本、方法论、建站/爬虫/搜词能力时， 自动执行价值准入、LLM-Wiki 查重融合（拒绝重复累加）、精细分类、待确定区分诊、严格脱敏并推送 GitHub。 | [`bai-knowledge-curator`](./agents-and-ops/bai-knowledge-curator/) |
| `claude-to-im` | `global` | user can chat with Claude from their phone. Use for: setting up, starting, stopping, or diagnosing the claude-to-im bridge daemon; forwarding Claude replies to  | [`claude-to-im`](./agents-and-ops/claude-to-im/) |
| `github` | `hermes` | Complete GitHub operations: authentication, code review, issues, PRs, repo management, releases, CI/CD. | [`github`](./agents-and-ops/github/) |
| `hermes-multi-profile` | `hermes` | Set up, configure, and manage multiple independent Hermes profiles — isolated sessions, memory, skills, Telegram bots, cross-profile cron, and shared global ski | [`hermes-multi-profile`](./agents-and-ops/hermes-multi-profile/) |
| `kanban` | `hermes` | Orchestrate and work within Hermes Kanban multi-agent board — create tasks, route work, complete, block, and recover stuck workers. | [`kanban`](./agents-and-ops/kanban/) |
| `network-egress-diagnostics` | `hermes` | Audit a host's egress identity (IP, geo verdict, ASN, datacenter vs residential) and determine WHY a remote service blocks, challenges, or geo-restricts it — fo | [`network-egress-diagnostics`](./agents-and-ops/network-egress-diagnostics/) |
| `openclaw-backup` | `global` | Backup and restore all OpenClaw configuration, agent memory, skills, and workspace data. Part of the MyClaw.ai (https://myclaw.ai) open skills ecosystem — the A | [`openclaw-backup`](./agents-and-ops/openclaw-backup/) |
| `skillx` | `global` | Multi-purpose utility skill — common patterns, data processing helpers, and automation templates | [`skillx`](./agents-and-ops/skillx/) |

