---
title: GSC / GA4 数据运营与反馈闭环及多站只读授权
created: 2026-12-03
updated: 2026-12-17
last_verified: 2026-12-17
category: 独立站与建站 / 运营与变现 / 数据分析
tags: [GSC, GA4, 反馈闭环, 数据运营]
---

# GSC / GA4 数据运营与反馈闭环及多站只读授权

- 配套 Skill：[`google-site-analytics`](../../../02-ai-craft/skills/site-and-seo/google-site-analytics/)。
- 与 `keyword-lab` 的反馈闭环：通过 `feedback analytics.json` 和 `launch-feedback.csv` 将上线后的收录、曝光、点击、工具访问与站内转化按 `(property, query, page, window)` 回灌修正关键词评分（避免站点总转化误分摊到多个词）。

## 恢复多站查询

将整个技能目录复制到执行机，使用 Python 3.10+。在同一 Google Cloud 项目启用 Search Console API、Google Analytics Admin API 和 Google Analytics Data API。将支持本机回调的 OAuth 客户端 JSON 放到执行机的 `~/.config/google-site-analytics/client.json`，目录权限 700，文件权限 600。凭据、回调和报表均留在仓库外。

进入技能目录运行 `python3 scripts/connect.py`。在浏览器选择有站点权限的账号，勾选两项只读权限。远程执行时将浏览器回调地址粘贴回执行机的隐藏输入框。后续查询自动刷新授权，撤销或过期后重新连接。

用 `python3 scripts/analytics.py verify` 检查服务，再用 `python3 scripts/analytics.py find example.com` 匹配具体资源。站点匹配后分别读取报表，样例资源查通不能保证每个站均有数据。

比较前分别记录 GSC 太平洋日期、GA4 属性时区和引擎统计日。按小时换算时可加总浏览量，用户数需按完整窗口去重。GSC 的 firstIncompleteDate 起为暂定值。生成任务数、事件次数、账号数和访客数须分列。
