# 精细分类决策树（Taxonomy Guide）

在决定一条新内容放进哪个目录时，严格按以下优先级向下匹配最细分目录；若同时强关联两个领域，遵循**「单一主档 + 双向交叉引用」**原则，不复制正文。

## 一级分类总览
1. **`00-profile/`**：主人画像、长期偏好、沟通与交付风格、全局工作流全景图。
2. **`01-bootstrap/`**：新 Agent 启动总纲（`AGENT_BOOTSTRAP.md`）、全局规则、跨 Agent 协作协议、本 Skill（`bai-knowledge-curator`）、各 Bot 的 `SOUL`/`MEMORY` 快照。
3. **`02-ai-craft/`**：跨业务通用的 AI 能力与协作心法：
   - `playbooks/`：Prompt 工程、多 Agent 协作、通用 AI 使用姿势；
   - `skills/`：按 5 大场景细分的全部 Skills 源码与 `INDEX.md`；
   - `mcp/`：MCP 清单与脱敏配置模板。
4. **`03-site-building/`**：**出海独立站 / 建站全链路（6 大阶段 × 15 个子目录）**：
   - `01-keyword-discovery/`（上游找词）：
     - `radar-and-sources/`：搜词雷达引擎、New-Term-Radar、EasyStarter、Google Trends 脚本与数据源；
     - `root-words-and-expansion/`：51 词根库、对标站拓词规则、裸词还原；
     - `auditing-and-scoring/`：26 维评分卡、V1~V4 一票否决红线、`keyword-lab` 评估工具与验证记录；
   - `02-site-planning-and-architecture/`（立项与架构）：
     - `niche-and-validation/`：立项优先级决策、「绝对不要做」避坑清单、竞品定价核查；
     - `domains-and-rdap/`：域名筛选、RDAP 域龄去伪、注册与 DNS 策略；
   - `03-product-and-frontend/`（建站开发与前端视觉）：
     - `templates-and-frameworks/`：官方 Pro 模板（AntD Pro / shadcn/ui / Arco / TDesign）、GeFeiSites 脚手架；
     - `ai-ui-design/`：AI 设计 Skill 姿势、去 AI 感打磨、Apple HIG 走查与配色排版规范；
     - `core-features-and-tools/`：工具站通用组件、交互体验、前端性能优化；
   - `04-seo-and-backlinks/`（SEO 与外链）：
     - `on-page-and-technical-seo/`：站内 TDK、Schema、内链、Sitemap、收录与 Core Web Vitals 审计；
     - `backlink-pools/`：外链目录池（605+ 目录 CSV）、博客评论池、外链参考资料合集；
     - `backlink-automation/`：Playwright 自动外链机架构、守护脚本与避坑经验；
     - `audit-reports/`：站点与外链审计报告（Markdown + 原始 CSV）；
   - `05-operations-and-monetization/`（运营与变现）：
     - `analytics-and-gsc/`：GSC / GA4 数据追踪与上线后转化反馈闭环；
     - `adsense-and-compliance/`：AdSense 审核合规、隐私政策、拒绝整改清单；
     - `payment-and-saas/`：Stripe 支付/订阅/积分、站长邮件转发、商业化定价比对；
   - `06-infrastructure-and-scraping/`（基础设施与爬虫采集）：
     - `scraping-and-crawlers/`：Scrapling MCP/CLI、Playwright、browser-act、Sitemap 监控爬虫、Google Sheets 同步脚本；
     - `vps-deploy-and-ops/`：VPS 无 sudo 环境运维、Orca 保活、Cloudflare Tunnel、GeFeiSites 部署避坑。
5. **`04-content-creation/`**：公众号与自媒体创作（`publishing-sop/` 发布规范 + `wechat-articles/YYYY-MM-DD/` 成稿归档）。
6. **`05-research/`**：行业调研与信息情报（`ai-industry/` AI 动态 + `deep-dives/` 横纵深度研究）。
7. **`06-life-and-personal/`**：生活实用专项（如 `renovation/` 装修选材与国标清单）。
8. **`99-inbox-triage/`**：**待确定区**（跨领域难定型、需主人拍板或临时灵感，先入此池并在 `PENDING.md` 登记）。
