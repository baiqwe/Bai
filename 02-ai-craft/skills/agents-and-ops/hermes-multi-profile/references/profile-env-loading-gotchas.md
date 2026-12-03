# Which `.env` a process actually sees (per-profile vs global)

Symptom that sent us here: a bot whose provider is `copilot-acp` works perfectly when its
gateway is started as `hermes -p <profile> gateway run`, but the **same profile selected inside
the web dashboard / TUI** fails on session open with:

```
agent init failed: Could not find the Copilot CLI command 'copilot'.
Install GitHub Copilot CLI or set HERMES_COPILOT_ACP_COMMAND/COPILOT_CLI_PATH.
```

…and the model shown is the *default* profile's model (e.g. `deepseek-v4-flash`) instead of the
profile's configured `gemini-4-hydrogen-high`. Users describe this as "切过去就没网 / it has no
network" — it is not a network problem.

## Root cause

- `tui_gateway/server.py` calls `load_hermes_dotenv(hermes_home=_hermes_home, ...)` **once at
  module import**, for the dashboard's *own* home (`$HERMES_HOME`, usually the default profile).
- Switching profile inside the dashboard goes through
  `set_hermes_home_override(profile_home)` (`hermes_constants.py`) — a **contextvar that only
  redirects `get_hermes_home()`** so `config.yaml`, skills and `state.db` resolve to the profile.
  It deliberately does **not** touch `os.environ` and does **not** re-run dotenv.
- Therefore every env var that lives only in `profiles/<p>/.env` is invisible to dashboard
  sessions: `HERMES_COPILOT_ACP_COMMAND` is unset → `agent/copilot_acp_client.py:_resolve_command()`
  falls back to the literal `"copilot"` → `hermes_cli/auth.py` raises `missing_copilot_cli`.
  Same mechanism explains "wrong model": model/provider resolution on that path falls back to the
  process-default config.

This applies to *any* profile-scoped credential consumed by the dashboard (API keys, base URLs,
ACP command/args), not just ACP.

## Diagnose in three moves

```bash
# 1) Map the processes first (who is long-lived, who is a per-panel child)
ps -o pid,ppid,cmd -p <pid>            # ppid 1 / rc.init = container main program — see Restart section
pgrep -u "$USER" -af "tui_gateway.entry|hermes -p .* gateway"
tr '\0' '\n' < /proc/<pid>/environ | grep -E '^HOME=|HERMES_HOME|HERMES_PROFILE'
```

> **`/proc/<pid>/environ` shows only the env at *exec* time.** Python's `load_dotenv()` mutates
> `os.environ` after exec, so dotenv-provided vars **never appear there**. Absence in
> `/proc/.../environ` is *not* evidence that the var is missing from the process — a
> `hermes -p <p> gateway` that is happily making ACP calls will still show no
> `HERMES_COPILOT_ACP_COMMAND` in its `/proc` environ. Use `/proc` only to read the *shape* of the
> env (`HOME`, `HERMES_HOME`, `HERMES_PROFILE` — these are exec-time and real); use move 2 below
> as the authoritative test of whether a process can resolve the provider.
>
> What the child env *does* tell you: `tui_gateway.entry` children spawned per dashboard panel
> carry `HERMES_HOME=/opt/data/profiles/<p>`, so they load that profile's `.env` at import and work.
> A stale panel (spawned before you edited `.env`) keeps the old env forever — close/reopen the
> panel to get a fresh child. Only the long-lived dashboard process itself and already-running
> children hold stale env.

```bash
# 2) Prove the profile .env is correct and merely unloaded
cd /opt/hermes && .venv/bin/python - <<'EOF'
import os
from hermes_cli.env_loader import load_hermes_dotenv
from hermes_cli.auth import resolve_external_process_provider_credentials as r
print("before:", os.getenv("HERMES_COPILOT_ACP_COMMAND"))
print("loaded:", load_hermes_dotenv(hermes_home="/opt/data/profiles/<p>"))
print(r("copilot-acp"))   # resolves command + shlex-split args, or raises missing_copilot_cli
EOF
```
If this succeeds, the `.env` file is fine — stop editing it.

```bash
# 3) Prove the external CLI itself is healthy before blaming the network
<cli> models          # confirm the model slug in model.default actually exists
```
Note `agy --gemini-dir ...` is only valid for the `acp` subcommand — passing it to `-p` makes
`agy` print its help text, which reads like a silent failure.

## Fix (survives `hermes` upgrades — no source patching needed)

Provider-scoped env vars must live in the **global** `$HERMES_HOME/.env` (the file the dashboard
loads at import), not only in `profiles/<p>/.env`. Put them in both: the profile file keeps the
per-profile gateway working, the global file makes the dashboard path work.

```bash
cat >> /opt/data/.env <<'EOF'
EOF
mkdir -p /opt/data/.local/bin && ln -sf /opt/data/home/.local/bin/agy /opt/data/.local/bin/agy
```
- `resolve_external_process_provider_credentials()` also calls `shutil.which(command)`, so a bare
  command name must be **on PATH**; an absolute path skips that check.
- The `_ARGS` value is `shlex.split`ed, so the quotes in `.env` are fine and `.gemini` paths with
  spaces work.
- Both env vars are read *only* by the `copilot-acp` path, so exposing them globally is harmless
  to profiles on DeepSeek/OpenRouter.
- A restart is needed for anything already running (`load_dotenv` runs at import), but **which**
  process to restart is the dangerous part — read the next section before touching the dashboard.
- Ask before restarting when the user has live sessions: restarting the dashboard tears down the
  in-flight agent turns.

## Restarting safely — the dashboard may BE the container's main program

Check the parent before you kill anything:

```bash
ps -o pid,ppid,user,cmd -p <dashboard_pid>
tr '\0' ' ' < /proc/1/cmdline; echo
```

- **`ppid` is `1` / `s6-svscan` / `rc.init`, or the docker CMD is `… hermes dashboard`** → this
  process is the container's *main program*. Killing it stops the container, and with it **every**
  bot on the box (and possibly your own session). There is no in-container way to bring it back
  (no docker socket, `/run/s6/container_environment` is root-owned). Say so plainly and give the
  user the one-liner to run on the host:
  ```bash
  docker restart <container-name>      # or: docker compose restart
  ```
  Do **not** run `hermes dashboard --stop` either: it kills the same PID.
- **`ppid` is `s6-supervise`** → safe to restart and it self-respawns. s6 binaries are usually not
  on `PATH`; call them absolutely, and the service dirs are named per component:
  ```bash
  /package/admin/s6/command/s6-svc -r /run/service/gateway-<profile>
  /package/admin/s6/command/s6-svstat /run/service/gateway-<profile>   # wait ~15 s, then check
  ```
  `s6-svstat` immediately after `s6-svc -r` still prints the **old** PID/duration — re-check after
  a short sleep (or `pgrep -af "hermes -p <p> gateway"`) before concluding the restart failed.
- `/run/service/dashboard` may exist but sit `down (exitcode 0), normally up` — that's the
  optional `HERMES_DASHBOARD`-gated slot, not the dashboard the user is browsing. Don't expect
  restarting it to change anything when the CMD is what's serving 9119.
- Panels: closing and reopening the profile's tab in the dashboard spawns a fresh
  `tui_gateway.entry` child that loads the new `.env`, so try that before asking for a container
  restart.
- While fixing up a profile, also delete a top-level `max_concurrent_sessions: null` line from
  `profiles/<p>/config.yaml` — it logs `config.yaml has empty section(s) … silently drop nested
  settings` on every session open. Profile `config.yaml` files *are* editable with the file tools
  (only the top-level Hermes config is guarded); re-parse with `yaml.safe_load` after editing.

## Verification ladder

1. **End-to-end in a fresh process** — the single best proof, because it exercises
   config → provider resolution → shim → external CLI:
   ```bash
   /opt/hermes/.venv/bin/hermes -p <p> -z "reply with exactly: PONG"   # expect: PONG
   ```
   If it prints `-z: no final response was produced` instead, that wrapper *hides* the provider
   error — fall through to move 2 to see the real cause.
2. **Shim round-trip, bypassing the agent loop** (also proves the model slug is accepted):
   ```bash
   cd /opt/hermes && .venv/bin/python - <<'EOF'
   import os
   os.environ["HERMES_COPILOT_ACP_COMMAND"] = "/abs/path/to/agy"
   os.environ["HERMES_COPILOT_ACP_ARGS"] = "acp --stdio --gemini-dir /abs/.gemini"
   from agent.copilot_acp_client import CopilotACPClient
   c = CopilotACPClient(acp_cwd="/tmp")
   print(c.chat.completions.create(model="<model.default>",
       messages=[{"role": "user", "content": "reply with exactly: PONG"}], timeout=150
   ).choices[0].message.content)
   c.close()
   EOF
   ```
3. `hermes -p <p> doctor` → profile listed with the intended model.
4. Open a session in the dashboard for that profile → no `agent init failed`, and the runtime
   footer/model badge shows the profile's model, not the default's.
5. `grep 'provider=copilot-acp' profiles/<p>/logs/agent.log | tail` → `Copilot ACP client created`
   followed by real `API call #N` lines. `in=0 out=0 total=0` is normal: the ACP shim does not
   report token usage.

Do **not** verify by grepping `/proc/<pid>/environ` for the provider vars — dotenv-filled vars are
invisible there (see move 1 above).

## Related misreads

- `Turn ended with pending tool result (agent may appear stuck)` in `errors.log` is the
  `max_turns` budget expiring mid-tool-call, not a provider outage.
- A `no network` / `Network is unreachable` style complaint from the user can come from the
  *Telegram* transport (`gateway.platforms.telegram_network` fallback-IP warnings in
  `errors.log`), which is unrelated to the model backend. Check `errors.log` before theorising.

