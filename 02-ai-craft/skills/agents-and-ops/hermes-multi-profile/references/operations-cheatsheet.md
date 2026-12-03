# Hermes Ops Cheatsheet — usage, sessions, skills, dashboard

Answers the recurring "how do I see usage / manage sessions / manage skills?" question for a
multi-profile install. Keep the CLI path and the slash-command split straight.

## 0. Find the binary first

`hermes` is often NOT on PATH. On the docker/tini/gateway layout it lives at the venv:

```bash
export H=/opt/hermes/.venv/bin/hermes      # or: $(command -v hermes)
pgrep -af hermes                           # shows every profile's `hermes -p <p> gateway run`
```

Every subcommand accepts `-p <profile>` — you never hand-edit another profile's files.

## 1. Usage / token analytics

| Where | Command | Shows |
|:--|:--|:--|
| Telegram | `/usage` | current-session tokens, provider rate-limit headers, cost est, Nous credits |
| Telegram | `/insights` | models used, per-platform split, top-tools ranking |
| Telegram | `/status` | session/model/token/context window |
| CLI | `hermes insights --days 30 [--source telegram] [-p <p>]` | same as /insights, scriptable |
| Web | dashboard → usage charts | enable `dashboard.show_token_analytics` first |

- `insights` reads the **local** state.db only. If it prints "No sessions found in the last N
  days" but `sessions list` clearly has recent rows, widen `--days` (the profile's data window
  may sit outside the default 7 days) — the two commands read the same store, so a mismatch is
  almost always a window/`--source` filter, not a broken DB.
- For a **subscription/OAuth provider (e.g. `openai-codex` via a ChatGPT plan)** the authoritative
  quota lives on the provider's own site (chatgpt.com/codex → Settings → Usage). `/usage` can only
  surface what the backend returns in rate-limit headers — it will NOT show a plan % gauge. Don't
  promise a quota bar for OAuth providers.

## 2. Sessions

| Where | Command |
|:--|:--|
| Telegram | `/sessions` (browse + resume), `/new`, `/resume`, `/title <t>`, `/branch`, `/compress` |
| CLI | `hermes sessions list` · `browse` · `stats` · `rename <id> "t"` · `export <id>` · `delete` · `prune` · `optimize` · `repair` |

`sessions stats` gives totals + DB size; `sessions repair` re-surfaces hidden sessions after schema drift.

## 3. Skills — the cli-only trap

**`/skills` is CLI-ONLY. Sending it in Telegram does nothing** (same for `/cron`, `/config`,
`/tools`, `/toolsets`, `/plugins`, `/platforms`, `/reload`, `/browser` — all `cli_only`). To
*manage* skills remotely you have only:

| Channel | Command |
|:--|:--|
| Telegram (gateway-safe) | `/commands` (browse commands **and** skills), `/bundles`, `/curator`, `/reload-skills` |
| CLI | `hermes skills list\|browse\|search <q>\|install <n>\|config\|update\|uninstall` |
| Web dashboard | skills panel (full management) |

`skills list` legend: `N hub-installed, N builtin, N local — N enabled, N disabled`. `builtin`
= tucked under `skills/` of the repo; `local` = `~/skills`; `hub` = installed via registry.

## 4. Web dashboard

```bash
hermes dashboard --status          # lists running dashboard PIDs
curl -s http://127.0.0.1:9119/api/status   # auth_required, gateway_running, platforms
```

- Default bind is **`127.0.0.1:9119`, no auth** (`dashboard.basic_auth.*` empty). It is a local
  tool — remote users cannot reach it directly. Give them an **SSH tunnel**, not an open port:
  ```bash
  ssh -L 9119:127.0.0.1:9119 user@server    # then open http://localhost:9119 locally
  ```
- Only expose it (`--insecure` / bind `0.0.0.0`) after setting basic auth — never before.
- `/api/health` may 401 while `/api/status` is open — that's expected, not a broken dashboard.

## 5. Discovering the slash-command surface from source

When `/help` is stale or you need the cli-only vs gateway split programmatically:

```bash
cd /opt/hermes && .venv/bin/python3 -c "
from hermes_cli.commands import COMMAND_REGISTRY
for c in COMMAND_REGISTRY:
    print(f'/{c.name:18s} [{c.category:16s}] ' + ('cli-only' if c.cli_only else 'gateway'))
"
```

`GATEWAY_KNOWN_COMMANDS` in `hermes_cli/commands.py` is the set of names the gateway will dispatch;
anything `cli_only and not gateway_config_gate` is silently ignored on Telegram/Discord.

