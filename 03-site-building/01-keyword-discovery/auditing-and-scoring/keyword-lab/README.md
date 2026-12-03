# Hermes 独立找词工具

工具在 `keyword-lab/` 内运行。旧采集器继续产出日报和导出文件，CLI 用只读方式接入。所有新状态写入指定 SQLite 数据库，每条评审和反馈输入随版本快照保留。此交付未注册定时任务。

## 快速试跑

以 Hermes bot 目录为起点，需 Python 3.11 或更新版本。

```sh
cd keyword-lab
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./examples/demo.sh
.venv/bin/python -m unittest -v
```

试跑输出 JSON 会给出快照和目录，目录内的 HTML 可直接用浏览器打开，Excel 含全部关键词、原始证据、Trends 相对指标、Google SERP、域名核验和避坑清单。样例 8 词均有中文释义，所有业务和 SERP 数据均为合成夹具。第二次试跑新增为零，快照编号保持一致。

## 生产入口与数据契约

```sh
.venv/bin/python keyword_lab.py --db state/keywords.sqlite scheduled --legacy \
  --out deliverables/latest --translation-queue state/pending.json
.venv/bin/python keyword_lab.py --db state/keywords.sqlite ingest --external export.xlsx
.venv/bin/python keyword_lab.py --db state/keywords.sqlite review --keyword 'csv invoice generator' \
  --serp examples/serp.json --assessment examples/assessment.json --translation examples/zh.json \
  --out deliverables/selected
```

`scheduled` 是 `run` 的同义入口，适合 Orca 或其他调度器按需调用，命令完成即退出。生产定时执行时建议使用绝对路径及固定数据库和输出目录。`--legacy` 读取当前最新旧产物，历史文件可用同名参数重复显式传入。`ingest` 只入库，`review` 可独立评审选定词，`run` 一次执行导入和评审。以下入口支持重复传参。

| 参数 | 格式与口径 |
|---|---|
| `--sitemap` | 旧统一日报 Markdown 的标题样本、Sitemap XML 或 gzip 的单个 urlset，也支持整理后的 JSON/CSV/XLSX。标题与 URL slug 是需求线索。XML 的 lastmod 保留为原始证据。 |
| `--easystarter` | 旧全量 CSV/XLSX 或带 items 的 JSON。保留热度、词根、时间范围及源文件记录。 |
| `--trends` | 旧 Google Trends 原始 JSON，按种子词分 top/rising。保留两种相对信号与请求环境。 |
| `--radar` | 旧雷达日报 JSON 的 leads。保留信号和上下文。 |
| `--external` | JSON 列表或 items 对象、CSV、活动工作表 XLSX。关键词字段用 query、keyword 或 term。可提供 zh、root、ref 和度量信息。 |
| `--aliases`、`--translation` | 两种 JSON 字典，分别为关键词到词簇、关键词到中文释义。 |
| `--serp`、`--assessment` | 关键词为键的 JSON，结构见 examples。前者记录 Google SERP 及查询环境，后者保存评分、证据、阻断理由与可选功能缺口标签。 |

词键使用 Unicode NFKC、大小写折叠和空白规整。来源仍保留原文，来源证据按完整记录及出处去重。两个通道同词聚合在一行，原始数据保留为多行。聚类优先使用人工映射，其次使用唯一来源词根，再按工具词规则或独立词归组。首次入库、来源首次发现、页面初见各自保留。

### 基准、SERP 与商业评审

- 外部搜索量使用 `metric=search_volume`，并明确 `provider, region, period, unit, method, value, ref`。例如 `US, 2026-10, monthly_searches, exact`。相同口径的 gpts 必须是单一、有限且大于零的值，同词同口径出现不同值时留空。成功匹配时以 gpts = 1×，各口径分别展示。Trends 的 top 和 rising 保留原单位、原窗口与种子词。
- SERP JSON 要标记 `engine=Google`，并记录 `region, device, observed, ref, organic, features`。自然位次以 1 至 10 为边界，广告等 SERP 特性放入 features。点击挤压为 0 至 5 的规则分，空数组表示已确认无特性，缺失表示未知。使用标题规则初判工具、教程意图，导入行可覆盖 `intent`。可提供 `gap` 和 URL 证据，并通过 assessment 的 `requirements`（如 `[{"label":"批量导入","terms":["batch import","bulk upload"]}]`）扫描十条标题和摘要以生成待复核假设。
- 每项用 0 至 5 分并补充相应 `*_evidence`。商业和站点适配越高越好，竞争和维护成本越低越好。适配证据应注明现有站点及可复用模块，维护证据应注明 API、内容更新或运营负担。评分权重依次为 25、20、20、15，匹配基准的需求加分上限 15，点击挤压最多扣 10。反馈最多调 ±8。缺关键证据保留观察。高置信且达到 65 分则优先做，具备完整 SERP 的候选达到 45 分可试验。明确且有证据的阻断可淘汰。
- 加 `--rdap` 启用 IANA 引导的注册局查询，默认最多对前 5 个有 SERP 的候选查询其自然结果域名及 .com/.ai/.io 精确匹配域名。可用 `--keyword` 对单词直接查，用 `--suffixes com,net` 改后缀。按公有后缀识别可注册域名。404 表示该注册局未找到记录，仍须到注册商核查是否可购。页面首见来自可信来源字段或本地最早 SERP 观测，页面发布时间另需取证。 [IANA RDAP 引导表](https://data.iana.org/rdap/dns.json)

### 反馈闭环

```sh
.venv/bin/python keyword_lab.py --db state/keywords.sqlite feedback analytics.json \
  --property sc-domain:example.com --start 2026-10-01 --end 2026-10-31 --dimensions query,page
.venv/bin/python keyword_lab.py --db state/keywords.sqlite feedback launch-feedback.csv
```

GSC 支持按 query/page 导出的 Search Analytics API JSON。上线反馈支持通用 CSV/JSON/XLSX，字段为 `property, query, page, start, end, launched, indexed, impressions, clicks, tool_visits, conversions`。两次导入按 property、query、page 与窗口合并，补充收录和站内转化时使用相同窗口和归因范围。避免把站点总转化重复分配给多个关键词。Search Console 有数据行限制，缺行保持未知。 [Search Analytics API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query)

下一次评审会保存本次反馈与校准输入。收录确认、上线后至少 28 天、至少 500 曝光、30 点击、30 工具访问，且转化数合法时才纳入。每个页面和词使用最新合格窗口，重叠窗口不累加。CTR 和工具转化率以 2% 先验收缩，再计算有上限的修正。阈值和先验是初始运营设定，规则版本号为 1.0.0。观察和试验合计保留约 10% 的稳定探索样本，至少 1 个。

### 补齐中文与已知限制

复用旧技能的词根分组、增量翻译队列、旧翻译缓存和快照工作流。迁移版 `batch_translate.py` 在当前目录内缺少初始化和请求头代码，使用独立翻译命令，支持每 40 词落盘续跑。

```sh
.venv/bin/python translate_queue.py state/pending.json state/translation.json --limit 600
.venv/bin/python keyword_lab.py --db state/keywords.sqlite run --legacy \
  --translation state/translation.json --out deliverables/latest
```

当前运行环境未配置翻译凭证，真实导出中的 933 个缺释义词已列入队列，表格保留全部 9,929 项。填入人工翻译字典也可补齐。真实 gpts 绝对搜索量、同口径 Google 前十导出及带站内转化的 GSC 反馈尚未接入，真实资料报告保留观察。RDAP 公网查到 `gpts.com` 注册日期，.ai 与 .io 本次状态留空。旧 Sitemap 日报只带标题样本，URL 新增量统计和工具导入样本数口径不同。
