# Memory

One line per fact, newest first. Longer notes go in memory/<topic>.md.

- 2026-12-03: 主人已授权直接脱敏提交并推送新沉淀资产到 `git@github.com:baiqwe/Bai.git`（本地仓库 `/opt/data/home/.orca/bots/bot-2/bai-repo`）；采用“会话按需 + 跨 Bot 投递”模式，不做本地文件监控与全盘定时同步。
- 2026-12-03: 资产库 `baiqwe/Bai` 采用 8 大一级目录逐层细分记录树（`00-profile` / `01-bootstrap` / `02-ai-craft` / `03-site-building` / `04-content-creation` / `05-research` / `06-life-and-personal` / `99-inbox-triage`），每次变更同步维护 `TREE.md`、`manifests/inventory.json` 与 `manifests/sync-log.md`。
- 2026-12-03: 拿不准分类的内容先入 `99-inbox-triage/` 并在 `PENDING.md` 登记编号（`T001` 等）与候选分类，由带 precheck 的定时提醒在有待处理条目时通知主人拍板。
- 2026-12-03: 跨 Bot 投递协议已写入 `~/.gemini/config/GEMINI.md` 并同步通知 `Hermes` 与 `找数据`；详见 `memory/bai-repo-blueprint.md`。
