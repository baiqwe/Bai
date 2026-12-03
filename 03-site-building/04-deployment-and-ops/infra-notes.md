# 建站运维与基础设施备忘（脱敏版）

> 更新日期：2026-12-03｜涉及域名隧道、邮箱、Token 等敏感配置均已脱敏，仅保留架构与避坑经验。

## 运行环境与工具链
- **VPS 约束**：无 `sudo`、无 `/dev/fuse`、3GB 内存；长耗时任务（如 8-12 小时的外链任务）严禁阻塞在短超时 cron 中，必须后台守护（`setsid` + `run.lock`）与交付解耦。
- **Agent CLI 路径**：`agy`、 `codex` 不在默认 PATH 中，脚本调用需使用绝对路径。
- **Orca 服务**：本地运行 `orcad` 并通过 Cloudflare Named Tunnel 暴露远程访问，由保活脚本每 5 分钟巡检拉起。
- **GeFeiSites 建站**：通过 `gefeisites` MCP 统一管理建站、主题、页面、域名绑定、Stripe 支付与邮件转发。

## 常见踩坑备忘
- 多 Profile Cron 脚本需放在对应 profile 的 `scripts/` 目录，勿误放通用目录导致反复报 `Script not found`。
- Telegram Bot 新建 Profile 环境变量必须为 `TELEGRAM_BOT_TOKEN`（非 `TELEGRAM_TOKEN`），且需显式设置 `model.default` + `model.provider`。
- Scrapling CLI 走浏览器抓取时需传入本地 `PLAYWRIGHT_BROWSERS_PATH` 并加上 `--ai-targeted` 过滤广告与提示词注入。
