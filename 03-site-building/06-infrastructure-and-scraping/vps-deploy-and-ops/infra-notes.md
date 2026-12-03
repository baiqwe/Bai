---
title: VPS / Orca / GeFeiSites 运维与避坑备忘（脱敏版）
created: 2026-12-03
updated: 2026-12-03
category: 独立站与建站 / 基础设施与爬虫 / 运维部署
tags: [VPS, Orca, CloudflareTunnel, 运维避坑]
---

# VPS / Orca / GeFeiSites 运维与避坑备忘（脱敏版）

- **VPS 运行约束**：无 `sudo`、无 `/dev/fuse`、3GB 内存；长耗时任务（如 8-12 小时外链机）必须使用后台守护（`setsid` + `run.lock`）与交付脚本解耦，避免被 120s 默认 cron 超时强杀。
- **Agent CLI 路径**：`agy`、`codex` 不在默认 PATH，脚本调用需使用绝对路径。
- **Orca 远程访问与保活**：`orcad` 跑在本地端口 + Cloudflare Named Tunnel 暴露远程访问，由保活脚本每 5 分钟巡检拉起。
- **多 Profile Cron 坑点**：脚本必须放在对应 Profile 的 `scripts/` 目录；新建 Telegram Profile 必须使用 `TELEGRAM_BOT_TOKEN` 并显式配置 `model.default` + `model.provider`。
