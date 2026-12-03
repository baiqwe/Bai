# Inspecting Usage, Sessions & Skills (CLI / gateway / dashboard)

How to answer "how do I see usage / manage sessions / manage skills?" for a Hermes install.
Three surfaces: **Telegram slash commands**, **CLI**, and the **web dashboard**. Each exposes a
different subset — the trap is assuming a CLI command also exists as a slash command (many don't).

## Find the binary first

`hermes` is often **not on `PATH`** in these environments. The real entry point is the venv
console script:

```bash
$H --version
```

Enumeration you'll want repeatedly:

```bash
$H --help                 # full subcommand list
$H -p <profile> status    # model / provider / API keys / fallback for one profile
```

## Usage / token analytics

| Surface | Command | Notes |
|:---|:---|:---|
| CLI | `$H insights --days 30` | Per-profile analytics: sessions, messages, input/output/total tokens, models used, platform breakdown, top tools. Add `-p <profile>`. `--source telegram\|cli\|cron\|subagent`. |
| Telegram | `/usage` | Current **session** token count + rate-limit headers + cost estimate + Nous credits. Fetches account usage from the provider off-loop; fail-open (empty if provider gives nothing). |
| Telegram | `/insights` | Same analytics as the CLI `insights` command, in chat. |

**Subscription-backed providers (e.g. `openai-codex` on a ChatGPT plan)** report their real
quota on the provider's own side — `/usage` only shows whatever rate-limit headers the backend
returns, which may be nothing. For Codex the authoritative quota is chatgpt.com/codex → Usage.

## Sessions

| Surface | Command |
|:---|:---|
| CLI | `$H sessions list` · `browse` (interactive picker w/ search+resume) · `stats` (totals + DB size) · `rename <id> "title"` · `export <id>` · `delete` · `prune` · `optimize` (merge FTS5 + VACUUM) · `repair` (fix malformed schema so hidden sessions reappear) |
| Telegram | `/sessions` (browse+resume) · `/new` · `/resume` · `/title` · `/branch` · `/compress` · `/status` |

Each profile has its **own** `state.db` — `-p <profile>` before `sessions` to read another
profile's history.

## Skills

| Surface | Command |
|:---|:---|
| CLI | `$H skills list` · `browse` · `search "kw"` · `install <name>` · `config` (interactive enable/disable) · `update` · `audit` · `uninstall` · `snapshot` (export/import configs) |
| Telegram | ❌ `/skills` is **cli-only** — cannot run in chat. |

## ⚠️ Gateway-vs-CLI-only slash commands (the gotcha)

The command registry (`hermes_cli/commands.py`) marks each command `gateway` (dispatchable
from Telegram/Discord/etc.) or `cli-only`. Common surprises:

- **Gateway (work in Telegram):** `/usage /insights /sessions /status /model /profile /new /resume /title /branch /compress /commands /help /bundles /curator /reload-skills /memory /cron?* /kanban /whoami`
- **CLI-only (do NOT work in Telegram):** `/skills` · `/config` · `/tools` · `/toolsets` · `/cron*` · `/history` · `/save` · `/plugins` · `/clear`

So "manage skills from Telegram" is **not** possible with `/skills` — options are the CLI
(`hermes skills …`) or the web dashboard. `/commands` in chat *browses* commands + skills but
doesn't install/toggle them. `*` = verify individually; some depend on a `gateway_config_gate`.

Enumerate the real list programmatically instead of guessing:

```bash
$H/.venv/bin/python3 - <<'PY'
from hermes_cli.commands import COMMAND_REGISTRY
for c in COMMAND_REGISTRY:
    scope = 'gateway' if not c.cli_only else 'cli-only'
    print(f'/{c.name:18s} [{c.category:15s}] {scope:8s} {(c.description or "")[:60]}')
PY
```

## Web dashboard

`hermes dashboard` runs a full web UI (config editor, API-key manager, session list, token
charts, skill management). Default **`127.0.0.1:9119`**.

```bash
$H dashboard --status        # shows running PID(s)
curl -s http://127.0.0.1:9119/api/status   # {"gateway_running":true,...}
```

- Binds **localhost only** by default → **not reachable from outside**. For remote access:
  SSH tunnel `ssh -L 9119:127.0.0.1:9119 user@server`, then open `http://localhost:9119`;
  or (risky) `--insecure` to bind `0.0.0.0` **plus** set `dashboard.basic_auth` — never expose
  unbounded, it holds API keys.
- In a container it may be launched by the s6 supervisor (`main-wrapper.sh hermes dashboard`);
  `dashboard --status` will list that wrapper PID alongside the python server PID — both are normal.

