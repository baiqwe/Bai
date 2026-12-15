---
title: 支付、订阅积分与站长商业化配置
created: 2026-12-03
updated: 2026-12-15
category: 独立站与建站 / 运营与变现 / 商业化与支付
tags: [Stripe, SaaS, 邮件转发, GeFeiSites, Dodo, Waffo]
cross_refs:
  - 03-site-building/03-product-and-frontend/templates-and-frameworks/a7s-builder-starter.md
---

# 支付、订阅积分与站长商业化配置

- **GeFeiSites 站群方案**：通过 `gefeisites` MCP 管理 Stripe 接入与自测（`stripe_connect` / `stripe_self_test` / `stripe_test_checkout`）、积分与订单对账（`credits_grant` / `orders_reconcile`）以及域名邮箱转发（`email_routing` → 转发至本地 `GEMINI.md` 配置的站长收件邮箱）。
- **自托管 Cloudflare 全栈 SaaS 方案**：参考 [`a7s-builder-starter.md`](../../03-product-and-frontend/templates-and-frameworks/a7s-builder-starter.md)（D1 原子积分账本 + Stripe / Dodo / Waffo 三渠道订阅、积分包与买断）。
