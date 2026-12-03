---
title: 域名筛选与 RDAP 域龄去伪策略
created: 2026-12-03
updated: 2026-12-03
category: 独立站与建站 / 立项规划与架构 / 域名与RDAP
tags: [RDAP, 域龄去伪, 域名策略]
---

# 域名筛选与 RDAP 域龄去伪策略

- **RDAP 域龄去伪**：在追踪新站时，利用 IANA RDAP 引导表（`https://data.iana.org/rdap/dns.json`）核查域名真实注册时间，自动剥离注册超过 6 个月的伪新站/老域名。
- **精确匹配域名检查**：对高优先级词自动探测 `.com` / `.ai` / `.io` 精确匹配域名状态（注意：RDAP 返回 404 仅表示注册局未查到记录，最终可购性需在注册商处确认）。
- **代码实现**：见 [`keyword-lab/domains.py`](../../01-keyword-discovery/auditing-and-scoring/keyword-lab/domains.py) 与 [`keyword_radar/collectors/rdap_client.py`](../../01-keyword-discovery/radar-and-sources/keyword-radar-engine/keyword_radar/collectors/rdap_client.py)。
