# 个人 AI 资产与知识记录树（TREE）

> 更新日期：2026-12-31｜由 `bai-knowledge-curator` 自动维护，每次变更同步刷新。

```text
Bai/
├── README.md                                                     # 资产库总览 + 给任意新 Agent 的一键初始化指令
├── TREE.md                                                       # 全库精细记录树（本文件）
├── WIKI_INDEX.md                                                 # LLM-Wiki 权威主题总索引（防重复累加入口）
│
├── 00-profile/                                                   # 【个人资料与偏好】
│   ├── owner-profile.md                                          # 主人画像、业务矩阵与交付偏好
│   └── workflows-overview.md                                     # 日常核心工作流全景图
│
├── 01-bootstrap/                                                 # 【新 Agent 一键初始化包】
│   ├── AGENT_BOOTSTRAP.md                                        # 切换 Agent 启动总纲
│   ├── skills/
│   │   └── bai-knowledge-curator/                                # ★ 可迁移核心 Skill（初始化 + LLM-Wiki 去重融合 + 脱敏脚本）
│   │       ├── SKILL.md
│   │       ├── references/taxonomy-guide.md
│   │       └── scripts/{wiki_dedup_check.py, sanitize_check.py}
│   ├── rules/
│   │   ├── global-rules.md                                       # 全局站长与协作规范（脱敏）
│   │   ├── cross-agent-curation-protocol.md                      # 多 Agent 协作投递协议
│   │   └── website-change-rules.md                               # 网站改动审批与存量保护
│   └── agents/{hermes, data-finder, curator}/                  # 现有 3 套 Bot 的 SOUL / MEMORY 快照（脱敏）
│
├── 02-ai-craft/                                                  # 【AI 使用姿势与能力资产】
│   ├── playbooks/                                                # 多 Agent 协作分工边界（含作战全能机器人/Codex）+ AI 前端设计索引
│   ├── skills/                                                   # 全部 40 个 Skills（5 大场景精细分组 + INDEX.md）
│   │   ├── INDEX.md
│   │   ├── site-and-seo/ (8，含 new-term-radar-v2、google-site-analytics/scripts 与 tests)
│   │   ├── frontend-and-design/ (4)
│   │   ├── content-and-media/ (14，含 lieflat-charts / writing-dna-skill / lieflat-less-ai-tone / lieflat-gongwen)
│   │   ├── research-and-scraping/ (5)
│   │   └── agents-and-ops/ (9，含 bai-knowledge-curator)
│   └── mcp/                                                      # MCP 清单与脱敏模板（gefeisites / scrapling）
│
├── 03-site-building/                                             # 【出海独立站 / 建站全链路（6 大阶段 × 15 子目录）】
│   ├── README.md
│   ├── 01-keyword-discovery/                                     # 一、找词与需求挖掘
│   │   ├── radar-and-sources/                                    # 搜词雷达四件套：9通道3段式统一引擎(keyword-radar-engine) / new-term-radar-v2 / new-term-radar / easystarter+trends
│   │   ├── root-words-and-expansion/                             # 51 词根库（seeds-51-roots.json）与拓词规则
│   │   └── auditing-and-scoring/                                 # 26维评分卡 CSV + keyword-lab 全套代码 + 验证记录
│   ├── 02-site-planning-and-architecture/                        # 二、立项规划与域名架构
│   │   ├── niche-and-validation/                                 # 立项决策标准 + 全球 OC 赛道 SEO 调研与两轮 54 词定量核验（含 Option B 破圈）
│   │   └── domains-and-rdap/                                     # 域名筛选与 RDAP 域龄去伪策略
│   ├── 03-product-and-frontend/                                  # 三、建站开发与前端视觉
│   │   ├── templates-and-frameworks/                             # 官方 Pro 模板选型清单 + a7S Builder 1.8.0（Cloudflare 原生开源建站基座）
│   │   ├── ai-ui-design/                                         # AI 设计 Skill 姿势 + 零伤SEO实机UI/UX体检指南与 Playwright 脚本
│   │   └── core-features-and-tools/                              # 重交互 Local-First 工具站开源技术选型（Dexie/xyflow/snapdom/mediabunny/docx+pdf）与性能优化区
│   ├── 04-seo-and-backlinks/                                     # 四、SEO 优化与外链建设
│   │   ├── on-page-and-technical-seo/                            # 站内与技术 SEO 规范 + 已起量工具站零干扰拓词指南
│   │   ├── backlink-pools/                                       # 605+ 外链目录总池 CSV + Cubox 外链原文合集
│   │   ├── backlink-automation/                                  # Playwright 自动外链机概览与守护脚本
│   │   └── audit-reports/                                        # 3 份审计报告 + 7 份 CSV 报表
│   ├── 05-operations-and-monetization/                           # 五、站点运营与商业变现
│   │   ├── analytics-and-gsc/                                    # GSC / GA4 数据与反馈闭环
│   │   ├── adsense-and-compliance/                               # AdSense 审核合规
│   │   └── payment-and-saas/                                     # Stripe 支付订阅与站长邮件转发
│   └── 06-infrastructure-and-scraping/                           # 六、基础设施与爬虫采集
│       ├── scraping-and-crawlers/                                # Scrapling 爬虫架构 + 303站 Sitemap 监控源码 + Sheets 同步脚本
│       └── vps-deploy-and-ops/                                   # VPS / Orca 运维避坑 + GeFeiSites 老站迁移 + WebHub Git 同步 + Oracle 抗封 IP 加固 + Cloudflare D1 雷达库 GC 治理
│
├── 04-content-creation/                                          # 【内容创作与自媒体】
│   ├── publishing-sop/wechat-publishing-sop.md
│   └── wechat-articles/{2026-11-30, 2026-12-02, 2026-12-03, 2026-12-09, 2026-12-14}/
│
├── 05-research/                                                  # 【行业调研与信息情报】
│   ├── ai-industry/2026-12-03-ai-models-and-ai-news-raw-v3.md
│   └── deep-dives/                                               # README + OC 赛道三件套（AI 宠物调研+MVP / OC 管理赛道 / 链接手册）
│
├── 06-life-and-personal/                                         # 【生活实用与个人专项】
│   ├── renovation/preferences-and-standards.md
│   └── quant-investing/baiquant/                                 # BaiQuant V2.2.2 规范 + V4 实证 + V6.0–V6.2 主基线 + V6.3 红利 P0 数据口径避坑与审计（含 raw-reviews/）
│
├── 99-inbox-triage/                                              # 【待确定区：分诊缓冲池】
│   ├── README.md
│   └── PENDING.md
│
└── manifests/                                                    # 【机器可读台账与同步日志】
    ├── inventory.json
    └── sync-log.md
```
