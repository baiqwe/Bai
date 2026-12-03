---
name: hermes-multi-profile
description: Set up, configure, and manage multiple independent Hermes profiles — isolated sessions, memory, skills, Telegram bots, cross-profile cron, and shared global skills.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [hermes, profiles, telegram, multi-agent, configuration, gateway, cron]
    related_skills: [hermes-agent]
---

# Hermes Multi-Profile Setup & Management

Run multiple independent Hermes agent instances on a single machine, each with isolated sessions, memory, skills, cron jobs, and Telegram bot. One profile can act as the control center receiving all cron reports.

## When to Use

- User wants different bots for different contexts (work vs personal vs dev)
- User creates multiple Telegram bots and wants each connected to a separate profile
- User needs profiles with distinct personalities, tool sets, and knowledge bases
- User needs cross-profile cron job scheduling or shared global skills

## Setup

See `references/multi-profile-setup.md` for the full step-by-step guide covering:
- Creating profiles from cloned defaults vs fresh blank profiles
- Writing the `.env` with API keys and Telegram tokens (with key-copying scripts to avoid redaction issues)
- Critical env var names: `TELEGRAM_BOT_TOKEN` NOT `TELEGRAM_TOKEN`
- Configuring the model per profile: `hermes config set model.default <name> --profile <name>`
- Setting personality in `SOUL.md`
- Starting gateways and troubleshooting

## Management

Load `references/multi-profile-management.md` for:
- Starting/stopping gateways and verifying status
- Gateway failure pattern table (wrong env var, no model, missing allowed users)
- Global shared skills via `skills.external_dirs`
- Cross-profile cron job scheduling and migration
- Architecture reference for multi-bot layouts

To answer "what are all the bots actually running?" — enumerate `profiles/*/cron/jobs.json`, read each job's prompt and script docstring, and interpret `last_status` correctly: `references/cron-fleet-audit.md`.

To answer "how do I see usage / manage sessions / manage skills?" — the three surfaces (Telegram slash commands, CLI, web dashboard), the exact `insights` / `sessions` / `skills` subcommands, and the **gateway-vs-cli-only slash-command gotcha** (e.g. `/skills` does NOT work in Telegram): `references/usage-sessions-skills-management.md`.


To answer "how do I see usage / manage sessions / manage skills / reach the web panel?" — command matrix across Telegram, CLI, and the dashboard, plus the cli-only-vs-gateway slash split, binary-path discovery, OAuth-quota caveat, and SSH-tunnel access: `references/operations-cheatsheet.md`.

To expose the dashboard to **remote browsers on a headless box with no SSH** (cloudflared quick tunnel + Caddy basic-auth, plus the `auto_https` and Host-header traps that make it return 400/empty-200): `references/dashboard-remote-access.md`.

## Changing a profile's model provider (incl. OAuth subscriptions)


Runnable probes shipped with this skill:

```bash
python3 scripts/list-codex-models.py <profile>    # what THIS account can actually use
./scripts/probe-codex.sh <profile> <model>        # real HTTP status + body
python3 scripts/probe-acp-cli.py --cmd <cli> --acp-args "<args>" --cwd <dir>  # is a CLI ACP-compatible?
```

## Running a bot on an external ACP agent (the `copilot-acp` shim)

Hermes ships a generic OpenAI-compatible shim (`agent/copilot_acp_client.py`) that spawns
**any** command speaking the Zed **Agent Client Protocol** over stdio and uses it as the chat
backend. It was written for GitHub Copilot but is fully retargetable via env vars — so you can
run a Telegram bot whose "brain" is an external coding-agent CLI (Antigravity `agy`, or any
ACP server), with Hermes keeping the session, memory, and tool layer.

```bash
hermes profile create <name> --clone-from default --description "..."
hermes -p <name> config set model.provider copilot-acp
hermes -p <name> config set model.default <model-hint>   # e.g. gemini-4-hydrogen-high
# profile .env — point the shim at the CLI:
#   HERMES_COPILOT_ACP_COMMAND=/abs/path/to/cli
#   HERMES_COPILOT_ACP_ARGS="acp --stdio --gemini-dir /abs/path/to/that/cli's/.gemini"
```

Routing fires when `provider == "copilot-acp"` (or base_url starts with `acp://copilot`).
`hermes status` will label it **"GitHub Copilot ACP"** even though the backend is your CLI —
that label is cosmetic. Full worked recipe (agy as the example) + verification ladder:
`references/acp-provider-setup.md`.

Pitfalls specific to this path:

- **Subprocess `HOME` is rewritten to the profile's own home** (`{HERMES_HOME}/home` in
  containers, via `apply_subprocess_home_env`). A CLI that stored OAuth under the *default*
  profile's home then can't find it → `session/new` fails with "Authentication required".
  Point the CLI at its real token dir explicitly (e.g. `agy --gemini-dir ...`); do NOT rely on
  `HOME` carrying over.
- **The shim denies every `session/request_permission`** (returns `cancelled`) and only allows
  fs read/write inside the session `cwd`. Fine for chat Q&A; the external agent cannot run
  shell commands through ACP, so answers degrade if it insists on its own tooling.
- **It replays the whole conversation as one prompt each turn** — continuity lives in Hermes'
  history, not the CLI's own session store.
- **`-z` hides ACP failures** as "no final response was produced". Bisect with
  `scripts/probe-acp-cli.py` (proves protocol compatibility standalone), then instantiate the
  shim directly to surface the real `session/new` error.
- **A profile's `.env` is NOT loaded when you switch profile inside the dashboard/TUI.** The
  dashboard loads dotenv once at import for its own home; `set_hermes_home_override()` only
  redirects config/db path resolution and never re-reads `profiles/<p>/.env`. So a bot that works
  as `hermes -p <p> gateway` can die in the dashboard with
  `agent init failed: Could not find the Copilot CLI command 'copilot'` (shim falls back to the
  literal `copilot`) **and show the default profile's model**. Fix: put the provider env vars
  (`HERMES_COPILOT_ACP_COMMAND` / `_ARGS`, keys, base URLs) in the **global** `$HERMES_HOME/.env`,
  symlink the CLI onto `PATH` (`shutil.which` is checked), then restart the gateway — and see the
  warning below before restarting the dashboard. Prove the `.env` is fine with
  `load_hermes_dotenv(hermes_home=...)` + `resolve_external_process_provider_credentials("copilot-acp")`
  in the venv python, and end-to-end with `hermes -p <p> -z "reply with exactly: PONG"`.
  **Do not diagnose from `/proc/<pid>/environ`** — it only holds exec-time env, so dotenv-filled
  vars never appear there and a perfectly working `-p` gateway looks broken.
  **Never `kill`/`hermes dashboard --stop` the dashboard before checking `ps -o ppid= -p <pid>`:**
  in a container it is frequently the CMD main program (ppid = `rc.init`), so killing it takes down
  every bot on the box — hand the user `docker restart <container>` instead. Per-panel
  `tui_gateway.entry` children are safe to respawn by closing/reopening the tab. Full recipe,
  verification ladder and the "user says 没网 but the CLI is fine" misreads:
  `references/profile-env-loading-gotchas.md`.
- **Before blaming the network, run the external CLI standalone** with the right `HOME`
  (`HOME=<cli_home> <cli> -p "reply PONG"`) and check `<cli> models` that the `model.default`
  slug exists. Watch the flag scoping: `agy --gemini-dir ...` is valid only for the `acp`
  subcommand — with `-p` it just prints help, which looks like a silent failure.

## Remote web access to the dashboard (browser, no SSH)

To reach `hermes dashboard` (127.0.0.1:9119) from a browser on another machine when the box
has no SSH: `cloudflared` tunnel → Caddy HTTP basic_auth reverse proxy → dashboard (kept on
loopback). The dashboard is a full UI (Chat + profile switcher + sessions + API keys) so one
URL lets you chat with any profile's agent. The Hermes auth gate stays OFF for loopback-bind
tunnels — put the password on the proxy. Full recipe, the exact working Caddyfile, and the
curl test ladder: `references/remote-dashboard-access.md`.

**Crucial pitfall — dashboard Chat "reconnect / session end":** chat runs over WebSocket
(`/api/ws`, `/api/pty`) and the WS guard validates BOTH `Host` and `Origin` against the bound
loopback host. Rewriting only `Host` is not enough — the browser's tunnel-domain `Origin` gets
`origin_mismatch` and the upgrade is refused. Add `header_up Origin http://127.0.0.1:9119`
alongside `header_up Host 127.0.0.1:9119` in the Caddy `reverse_proxy` block.

## Pitfalls

- **Gateway restart from chat** is blocked inside the gateway process. Kill the PID directly — under `s6-supervise` the child is respawned automatically, so `kill -TERM <pid>` on its own gives you a fresh gateway (`s6-svc` need not be on PATH). Confirm with a new PID from `ps aux | grep 'hermes -p <name>'` and a tail of `profiles/<p>/logs/gateway.log` showing `Starting Hermes Gateway...` + `Active profile: <p>`. Restart is also required to pick up a changed `cron.script_timeout_seconds`. **Check `ps -o ppid= -p <pid>` first:** this only holds for `s6-supervise`-parented `gateway-<profile>` children. A `hermes dashboard` PID parented by `rc.init`/`s6-svscan` is the container's CMD main program — killing it stops the container and every bot. s6 binaries live at `/package/admin/s6/command/` (`s6-svc`/`s6-svstat` are not on PATH), services at `/run/service/gateway-<profile>`, and `s6-svstat` still prints the old PID for ~15 s after `s6-svc -r` — sleep, then re-check.
- **`hermes config set` is the only way to change config.** A direct `patch`/`write_file` on `config.yaml` is refused: *"Refusing to write to Hermes config file … Agent cannot modify security-sensitive configuration."* Use `hermes config set <dotted.key> <value>`, adding `-p <profile>` for another profile. Remember the scheduler reads **its own profile's** config, so one set does not fan out to the rest.
- **Missing API key in new profile** — must copy from main `.env` using the quiet script (never type by hand)
- **Fresh profile has no model** — `hermes profile list` shows empty model; configure it or the gateway defaults to a wrong model name
- **Cron still on old profile after migration** — always remove cron from old profile after creating on new one
- **`last_status: error` is not proof a job failed.** Reports are commonly written to disk in full, then the LLM analysis/delivery step dies (402 out-of-balance, 503 busy, tool-call limit) and the job is marked error. Check `profiles/<p>/sessions/request_dump_cron_*.json` for the real cause and the mtime of the newest output file before calling anything broken. See `references/cron-fleet-audit.md`.
- **`no_agent` scripts get a 120 s default timeout** (`cron/scheduler.py: _DEFAULT_SCRIPT_TIMEOUT`). Long-running ones report `Script timed out after 120s` forever. Two levers, both needed: raise it **per profile** (the scheduler reads its own profile's config, so setting it once in the default profile does nothing for others) and restart that profile's gateway to pick it up:
  ```bash
  hermes config set cron.script_timeout_seconds 1200            # current profile
  hermes -p work config set cron.script_timeout_seconds 1200    # another profile
  # or env: HERMES_CRON_SCRIPT_TIMEOUT=1200
  ```
  For multi-hour jobs, also split into a *detached start* job + a *marker-based deliver* job rather than blocking the scheduler — pattern in `seo-growth-pipeline/references/cron-job-config.md`.
- **Cron script interpreter depends on the extension, and that decides which libraries you get.** A `.py` script runs under `sys.executable` — i.e. the **Hermes venv python**, which already has `aiohttp`, `requests`, `openpyxl`, etc. A `.sh` script runs via `bash`, so a bare `python3` on PATH is the *system* interpreter and will `ModuleNotFoundError` on those. Either name the script `.py`, or have the `.sh` wrapper exec the venv python explicitly:
  ```bash
  #!/bin/bash
  exec /opt/hermes/.venv/bin/python3 /opt/data/somewhere/monitor.py
  ```
  Don't "fix" the resulting import error by pip-installing into the system interpreter (PEP 668 will refuse) — use the venv.
- **Long-lived job wiring is not done until cron reports it as scheduled.** After creating a job, confirm with `hermes -p <p> cron status` (`✓ Gateway is running — cron jobs will fire automatically` + the next run time) rather than trusting the create output alone, and sanity-check that the script path is relative to that profile's `HERMES_HOME/scripts/` and is executable.
- **A cron `--script` resolves against `<HERMES_HOME>/scripts/`, NOT `~/.hermes/scripts/` — and those differ whenever `HOME != HERMES_HOME`.** In a container `~` (`$HOME`) is e.g. `/opt/data/home` while the default profile's `$HERMES_HOME` is `/opt/data`; a script dropped in `~/.hermes/scripts/` is invisible to the scheduler, which looks in `/opt/data/scripts/`. Symptom with `deliver=origin`: **the job logs `Script not found: /opt/data/scripts/<name>.sh` and re-delivers that error to the chat every single interval** (a `*/5` job = a spam every 5 min). Two traps compound this: the `cronjob` create-validation error text says *"must be relative to ~/.hermes/scripts/"* (misleading — that's the tool's `Path.home()`, not the scheduler's `HERMES_HOME`), and copying the file "somewhere under .hermes" feels done. **The `Script not found: <full path>` message prints the exact path the scheduler wants — put the script there** (default profile `/opt/data/scripts/`, a named profile `/opt/data/profiles/<p>/scripts/`), `chmod +x`, then `hermes -p <p> cron run <id>` once and confirm the newest `cron/output/<job>/<ts>.md` flips from `Status: script failed` to `Status: ok`/`silent (empty output)`.
- **`agent.max_turns` is re-read from `config.yaml` on every cron run — no gateway restart needed** (`cron/scheduler.py` does a fresh `yaml.safe_load(config.yaml)` inside `run_job`; the model, `max_turns`, prefill, toolsets all come from that per-run load). This is the fix for jobs ending in `max_iterations_reached(30/30)` while `response_len` is large: the agent wrote the full report in its final message but exhausted turns, so the framework marks the run failed and stores only `RuntimeError: <whole report>` — the report is *not* lost, it's in `cron/output/<job>/<ts>.md`. Root cause is usually a low `agent.max_turns` (e.g. 30) in the profile config overriding the scheduler default of 90. Raise it per affected profile (edit `profiles/<p>/config.yaml` `agent.max_turns: 90` — profile configs are editable with file tools; only the top-level config is guarded) and it applies on the next scheduled run. (Contrast: `cron.script_timeout_seconds` *is* read at scheduler init, so that one still needs a gateway restart — see above.)
- **Cross-profile cron CLI** — every cron subcommand accepts `-p`, so you never have to hand-edit another profile's `jobs.json`:
  ```bash
  hermes -p wl cron list
  hermes -p wl cron create "0 19 * * *" --name "..." --script x.sh --no-agent --deliver origin
  hermes -p wl cron edit <job_id> --script new.sh --schedule "0 6 * * *"
  ```
  Hand-editing `jobs.json` risks the running scheduler overwriting your change; go through the CLI.
- **Consolidating duplicate jobs across profiles** (common: three bots each running a near-identical sitemap/weekly monitor). Merge the *inputs* first — extract each script's `SITES` list via `ast.literal_eval`, dedupe by normalised domain, keep the highest priority — then keep ONE canonical job and **pause** the others with `cron pause` instead of deleting. Paused jobs keep their scripts on disk, so `cron resume <id>` is a one-command rollback if the merge turns out wrong. State the before/after (e.g. 467 entries → 303 unique domains) so the consolidation is auditable. **When the duplicates are *agent* jobs (not scripts), the tell is that several jobs share the same `deliver`/`origin` chat** — e.g. three Google-Trends jobs + two Roblox jobs all posting into one `trends` group every morning, so the group gets N copies of the same theme. Group jobs by output destination, keep ONE per theme (pick the one whose `last_status: ok` and whose newest `cron/output/<job>/<ts>.md` is the largest/richest, so it works even before any `agent.max_turns` fix lands), and `pause` the rest. Verify with a re-inventory of `profiles/*/cron/jobs.json` (active-count before → after).
- **Hermes' bundled `DEFAULT_CODEX_MODELS` is not the account's catalog.** `gpt-5.5` / `gpt-5.3-codex` etc. can all return `HTTP 400 "…not supported when using Codex with a ChatGPT account"`, subreason `model_not_in_accessible_catalog`, while the account actually exposes a different generation entirely. Enumerate with `scripts/list-codex-models.py` **before** choosing `model.default`. The `client_version` query param on `/codex/models` is mandatory — omitting it is a 400, not a default.
- **`hermes config set fallback_providers '[json]'` stores a string, not a list.** The loader expects a YAML list of dicts, so the chain silently ends up empty. Rewrite the line in `profiles/<p>/config.yaml` as a proper `- provider: … / model: …` list and verify with `hermes -p <p> fallback list`. (`hermes fallback add` is an interactive picker, so the YAML edit is the scriptable path.) Editing a *profile's* `config.yaml` with the file tools is allowed; only the top-level Hermes `config.yaml` is guarded.
- **Back up `profiles/<p>/config.yaml` before repointing a bot at a new provider.** One `cp ...bak-$(date +%F)` makes switching a bot's whole personality/model back to the old provider a one-command rollback.
- **A model/provider change needs a gateway restart to take effect** — same `kill -TERM $(pgrep -f "hermes -p <p> gateway")` + s6-respawn dance as above, then confirm `✓ telegram connected` and `hermes -p <p> status` showing the new Model/Provider.
- **`/skills`, `/cron`, `/config`, `/tools`, `/toolsets`, `/plugins`, `/platforms`, `/reload` are `cli_only` — they are silently ignored on Telegram/Discord.** Don't tell the user to send `/skills` in chat. Gateway-safe skill entry points are `/commands` (browses commands *and* skills), `/bundles`, `/curator`, `/reload-skills`; real management is CLI (`hermes skills …`) or the web dashboard. Discover the split from source with the one-liner in `references/operations-cheatsheet.md`.

