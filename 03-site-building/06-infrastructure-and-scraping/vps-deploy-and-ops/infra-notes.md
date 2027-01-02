---
title: VPS / Orca / GeFeiSites 运维与避坑备忘（脱敏版）
created: 2026-12-03
updated: 2027-01-02
category: 独立站与建站 / 基础设施与爬虫 / 运维部署
tags: [VPS, Orca, CloudflareTunnel, Cloudflare-D1, 运维避坑]
cross_refs:
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-legacy-migration-playbook.md
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/gefeisites-git-sync/README.md
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/oracle-vps-ip-block-hardening-2026-12.md
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/cloudflare-d1-bloat-gc-and-zero-cost-guard-2027-01.md
---

# VPS / Orca / GeFeiSites 运维与避坑备忘（脱敏版）

- **GeFeiSites 全站 Git 双向同步底座（WebHub）**：详见 [`gefeisites-git-sync/`](./gefeisites-git-sync/README.md)（纯标准库 `gfs_client.py` / `pull_sites.py` / `push_site.py`，`.sync_snapshot.json` 防覆盖锁 + 迁移站签名 preview 资源兜底 + 自动 `preview`/`check`）。
- **GeFeiSites 老站迁移与备份指南**：详见专题文档 [`gefeisites-legacy-migration-playbook.md`](./gefeisites-legacy-migration-playbook.md)（`esbuild+preact` 组件复用、`build_static.py` 静态导出、`sitemap.xml`+`redirect_check` 零风险验收、`legal_missing` 与暗色模式变量消警）。
- **VPS 运行约束**：无 `sudo`、无 `/dev/fuse`、3GB 内存；长耗时任务（如 8-12 小时外链机）必须使用后台守护（`setsid` + `run.lock`）与交付脚本解耦，避免被 120s 默认 cron 超时强杀。
- **Agent CLI 路径**：`agy`、`codex` 不在默认 PATH，脚本调用需使用绝对路径。
- **Orca 远程访问与保活**：`orcad` 跑在本地端口 + Cloudflare Named Tunnel 暴露远程访问，由保活脚本每 5 分钟巡检拉起。
- **多 Profile Cron 坑点**：脚本必须放在对应 Profile 的 `scripts/` 目录；新建 Telegram Profile 必须使用 `TELEGRAM_BOT_TOKEN` 并显式配置 `model.default` + `model.provider`。
- **公网 IP 被墙 / 失联加固 SOP**：详见 [`oracle-vps-ip-block-hardening-2026-12.md`](./oracle-vps-ip-block-hardening-2026-12.md)（代理只留 VLESS+Reality 并下线 Hy2/SS2022；Tailscale `100.x` 内网管理；OCI 备用预留 IP 换绑；实例串口控制台需先设本地密码；Hermes 外连轮询不受 IP 影响）。
- **Cloudflare D1 雷达库空间膨胀治理、自动 GC 与 ARM `gh` 避坑**：详见 [`cloudflare-d1-bloat-gc-and-zero-cost-guard-2027-01.md`](./cloudflare-d1-bloat-gc-and-zero-cost-guard-2027-01.md)（内容寻址 `needs-*`/`flow-*`/`slice-*` 发布后 fail-closed 自动 GC、`capacity.py` 刷新快照后字节预留去重、先 `0600` 备份同步清本地 `published` 键、`d1 info` vs `d1 list` 缓存差、多库/套餐核验及 ARM64 下误装 x86-64 `gh` 二进制坑）。
