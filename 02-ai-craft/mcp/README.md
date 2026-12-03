# MCP 能力清单与脱敏接入说明

> 更新日期：2026-12-03｜本目录仅记录 MCP 能力结构与占位符模板，**绝不存放任何真实 API Key / Token / Header**。

| MCP 名称 | 协议/运行方式 | 核心能力 | 使用场景 | 密钥配置项 |
|---|---|---|---|---|
| `gefeisites` | Remote HTTP MCP (`https://engine.stepsnip.com/mcp`) | GeFeiSites 建站全链路管理（建站、域名绑定、页面/主题、Stripe/SaaS、发布、数据统计、外链/游戏站） | 出海工具站批量建站与运维 | `Authorization` / Header（由本地安全配置注入） |
| `scrapling` | Local MCP Server（`uv tool install "scrapling[ai]"`） | 静态/动态网页抓取、Playwright 隐身浏览器、元素提取、网络请求捕获 | 竞品调研、外链目录挖掘、结构化数据采集 | 无需远程 Key；需设置 `PLAYWRIGHT_BROWSERS_PATH` |

## 新环境恢复步骤
1. 复制 [`mcp_config.template.json`](./mcp_config.template.json) 到本地 Agent 的 MCP 配置目录。
2. 将 `<GEFEISITES_AUTH_HEADER>` 替换为自己的真实凭证。
3. 安装 Scrapling：`uv tool install "scrapling[ai]"` 并配置本地 Playwright Chromium 路径。
