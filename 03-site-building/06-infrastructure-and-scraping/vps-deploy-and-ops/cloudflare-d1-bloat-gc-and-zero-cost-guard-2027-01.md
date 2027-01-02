---
title: Cloudflare D1 雷达库空间膨胀定位、自动 GC 与零付费保护治理实战
created: 2027-01-02
updated: 2027-01-02
last_verified: 2027-01-02
category: 独立站与建站 / 基础设施与爬虫 / 运维部署
tags: [Cloudflare-D1, 自动GC, 零付费保护, 雷达库运维, 容量治理, ARM避坑]
cross_refs:
  - 03-site-building/06-infrastructure-and-scraping/vps-deploy-and-ops/infra-notes.md
  - 03-site-building/01-keyword-discovery/radar-and-sources/README.md
  - 03-site-building/03-product-and-frontend/templates-and-frameworks/a7s-builder-starter.md
source: 找数据 Bot（Item #422，baiqwe/radar-intelligence main@02a6501 实盘验证，2027-01-01/02）
---

# Cloudflare D1 雷达库空间膨胀定位、自动 GC 与零付费保护治理实战

> **背景与战果**：雷达主库（`term-radar-<REDACTED_ID>`）在定时同步周期撞上 **340 MB 保护性停机线**（`EXIT=75`）。经系统排障、先备份再安全 GC、接入发布后自动回收，并在 `2027-01-02 09:20 UTC` 实盘周期（`cycle-2027-01-02-1`，`baiqwe/radar-intelligence` `main` @ `02a6501`，36/36 单测通过）验证生效：
> - 主库实占由 **`288.51 MB → 202.94 MB`**（净减 **85.57 MB / -29.7%**），实盘新周期盘中冲高至 `244.17 MB` 后由发布后自动 GC 即时回落至 **`207.72 MB`**；
> - 盘点全账号 23 个 D1 库后，仅安全清理无线上依赖的历史预发库 `gptimage2-staging`（释放 **`100.96 MB`**），全程零业务中断、零放宽保护线。

---

## 一、触发 340 MB 停机线的双重根因

1. **孤立内容寻址快照与 A/B 失活槽位只增不删（实际垃圾 87.33 MB / 4,586 行）**：
   - `ops/demand.py` 每次发布写入新内容寻址页 `needs-<hash>#0`、`flow-<hash>#0` 后切换 `needs#0` 指针，但从不删除旧页；
   - `ops/term_index.py` 采用 A/B 双缓冲槽位 `slice-(d|q|p)<n>-{0|1}#0` 切换 `term-index#0` 指针，但从不清理失活槽位与冗余分页；
   - 结果 `graph_pages` 膨胀至 **55,057 行 / 194.23 MB**（占总载荷 86.3%），其中孤立页精确拆解如下：

| 前缀 | 清理前总行数 | 活跃行数 | 可回收孤立行 | 可回收垃圾（原始 JSON） |
|---|---:|---:|---:|---:|
| `needs-*` | 3,506+ | 143 | **3,454** | ~31+ MB |
| `flow-*` | 560 | 37 | **523** | ~4.8+ MB |
| `slice-d*` | 512 | 256 | **256** | 18.58 MB |
| `slice-q*` | 128 | 64 | **64** | 15.46 MB |
| `slice-p*` | 583 | 294 | **289** | 7.46 MB |
| **合计回收** | — | — | **4,586 行** | **87.33 MB** |

2. **`ops/capacity.py` 字节预留双重计数（实增 2.97 MB 虚报 50.68 MB）**：
   - `Monitor._check()` 刷新 `wrangler d1 info DB` / `d1 list` 最新容量快照后，仍把过去 `900s` 内历史请求的 `2 × size` 字节预留叠加到最新读数上；
   - 导致该周期实际仅写入 `2.97 MB`（`285.54 → 288.51 MB`），却虚增 **`50.68 MB`** 预留（`288.51 + 50.68 = 339.19 MB`），下一批即撞 `340 MB` 硬停机线。

---

## 二、标准治理 SOP（先 0600 备份 → Fail-Closed 回收 → 发布后自动 GC）

### 1. 可逆冷清理（零业务损失）
1. **活跃指针核真**：先从 D1 实读 `needs#0`（180 条活跃 `needs-*`/`flow-*` 指针，`missing=0`）与 `term-index#0`（614 条活跃 `slice-*` 槽位），确认结构完整后才允许进入删除；
2. **避开写锁 + 0600 加密权限备份**：等运行中周期退出释放 `cycle.lock`，运行 `ops.graph_gc --kind all --scan-d1 --apply --backup --batch-size 40`，先以 **`0600` 权限**压缩备份全量待删行（87.33 MB JSON → 11 MB `.jsonl.gz`）；
3. **分批删键 + 清理本地发布缓存**：按主键分批删除 4,586 行，**同步删除本地 `graph.db` 的 `published` 表对应键**（关键细节：防止未来内容哈希回退到历史值时误判“已发布”而跳过重传）；
4. **验证 D1 自动空间回收**：`wrangler d1 info DB` 立即从 `288.51 MB` 降至 `202.94 MB`（消耗 74,118 行读、4,586 行写），线上前端及全部 API 抽样均返回 `HTTP 200`。

### 2. 长效代码防反弹修复（`baiqwe/radar-intelligence` `main` @ `02a6501`）
- **新增 `ops/graph_gc.py`（Fail-Closed 回收器）**：
  - 严格以 D1 实读指针（`needs#0` / `term-index#0`）为准，结构校验失败立即中止绝不误删；
  - 支持 CLI 离线扫描清理与发布后内联 `prune_after_publish()`，且**绝不吞掉 `capacity.Stop` 保护异常**。
- **接入发布链路**：修改 `ops/demand.py` 与 `ops/term_index.py`，在新指针落库后立即回收旧 `needs-*`/`flow-*` 与失活 `slice-*` 槽位；实盘 `cycle-2027-01-02-1` 验证盘中峰值 `244.17 MB` 自动回落至 **`207.72 MB`**。
- **修正 `ops/capacity.py` 预留去重（硬保护线零放宽）**：
  - 保持全部硬红线不动：`radarBytes=340 MB`、`totalBytes=3.5 GB`、`rowsRead=3.5M`、`rowsWritten=70K`、`requests=70K`、`rows_read_24h=4M`、`rows_written_24h=70K`；
  - 刷新 `snapshot()` 后不再对 `totalBytes`/`radarBytes` 重复叠加 `sample_epoch - 60` 之前的旧字节预留（`requests`/`rowsRead`/`rowsWritten` 仍保留完整 `900s` 滑窗）。

---

## 三、Cloudflare D1 运维、零付费边界与本机环境避坑清单

1. **`wrangler d1 info` vs `wrangler d1 list` 缓存差异**：
   - 大批量 `DELETE` 后，`wrangler d1 info <DB>` 的 `database_size` 会**立即反映回收后大小**（如 `202.94 MB`），而 `wrangler d1 list` 的 `file_size` 存在短时元数据缓存仍报旧值（`288.51 MB`）；
   - 保守容量监控取 `max(database_size, file_size)` 时会短暂报 `WARN`，属正常缓存延迟，同步后自动回落。
2. **多库清理铁律（绝不盲删在用库）**：
   - 盘点 Cloudflare 账号下全部 23 个 D1 库并与 31 个 Workers 脚本逐一比对依赖关系；
   - 仅清理确认无任何线上 Worker 依赖的历史旧库（如 `gptimage2-staging`，释放 `100.96 MB`），严禁触碰在用主库、`bridge-*-content` 及 `webhub-*-editorial`。
3. **Free vs Workers Paid 套餐核验盲区**：
   - Cloudflare D1 Free 额度上限为 **10 个库 / 单库 500 MB / 总计 5 GB / 日读 500 万行 / 日写 10 万行**；
   - Wrangler OAuth Token 调用 `/accounts/:id/billing/profile` 与 `/subscriptions` 默认返回 **`HTTP 403 Forbidden`**（缺少 billing scope）。若账号已出现 `>10` 个 D1 库、`default_usage_model: standard` 或某库开启 `read_replication: auto` 等信号，往往说明处于 Workers Paid（$5/mo）或历史豁免，**必须去 Cloudflare Dashboard → Billing 人工核实**，切勿仅靠 CLI 推测。
4. **ARM64 环境误装 x86-64 `gh` 二进制坑**：
   - 本机 `~/.local/bin/gh` 若为 `x86-64` ELF，在 `aarch64`（ARM64 Linux）主机上执行会直接报 `Exec format error`；运维脚本应避免无检查强依赖该路径，或替换为 `linux_arm64` 原生发行版。
