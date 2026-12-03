# Hermes 找词工具验证记录

验证日期 2026-11-30 UTC。以下生产输入通过读取旧落地文件核验，旧任务维持原运行路径。

| 输入 | 导入记录 | 原样重跑新增 |
|---|---:|---:|
| EasyStarter 全量 CSV | 8,997 | 0 |
| Google Trends 2026-11-30 原始 JSON | 1,175 | 0 |
| 新词雷达 2026-11-30 日报 | 29 | 0 |
| Sitemap 2026-11-30 日报标题样本 | 40 | 0 |
| 合计 | 10,241 | 0 |

横跨来源共 9,929 个唯一词。8,996 个已有中文释义、933 个待补译。真实样本缺 gpts 同口径绝对搜索量、Google 前十自然结果与对应 GSC 和站内转化，全部归观察。旧雷达日报有可用 leads，旧评审记录显示缺 AIsa 凭证。

## 合成样例

| 关键词 | 分档 | 得分 | 依据 |
|---|---|---:|---|
| csv invoice generator | 优先做 | 86 | gpts 2.9 倍、前十自然结果、挤压 3/5、合格反馈 +8 |
| invoice template editor | 试验 | 51 | gpts 0.3 倍、前十自然结果、未收录反馈未调整 |
| glitch text generator | 观察 | — | GB 搜索量与 US 基准不比，Trends 两类值各自保留 |
| brand movie downloader | 淘汰 | — | 样例明确记录授权阻断 |

样例 8 个唯一词、12 条来源证据，4 档都出现，中文 8/8。重复导入新增 0，快照 `9cf6176c07f636bb` 保持相同。Excel 重新读取得到关键词 8 行、SERP 自然结果 20 行、Trends 相对指标 2 行。另用两个输入文件验证 GSC 点击、曝光可和同一范围的工具转化合并。

## 注册局实测

- `gpts.com` 已注册，注册事件为 1999-04-06 04:00:00 UTC。 [Verisign RDAP](https://rdap.verisign.com/com/v1/domain/gpts.com)
- `gpts.ai` 与 `gpts.io` 本次未取得可确认结果，状态与日期留空。
- 样例 SERP 的日期来自独立页面观察数据，注册日期来自 RDAP。网络查询时间写入快照。

`python -m unittest -v` 四项回归通过，覆盖同口径基准、四档与 SERP、未收录与少样本反馈、RDAP 身份校验。真实导出 HTML 和全量 Excel、样例 HTML 与 Excel、以及 RDAP Excel 均在交付包内。
