# Antigravity CLI (agy) — install, headless login, and ACP-as-provider wiring

Google's terminal-first coding agent. Works well on headless/SSH servers. Two ways to
use it from Hermes: (a) shell out `agy -p`, or (b) wire it as a first-class **provider**
so a whole Telegram bot runs on Gemini 4 / Claude 4.6 / GPT-OSS.

## 1. Install (verified on Debian 13, x86_64, no DISPLAY)

```bash
curl -fsSL https://antigravity.google/cli/install.sh -o /tmp/agy_install.sh
bash /tmp/agy_install.sh          # downloads SHA512-verified native binary
# binary: ~/.local/bin/agy  (PATH appended to ~/.bashrc, NOT the live default PATH)
export PATH="$HOME/.local/bin:$PATH"
agy --version                     # 1.5.x
```

## 2. Headless Google login (device-style OAuth)

Run the TUI under a PTY; pick "Google OAuth"; it prints an `accounts.google.com/o/oauth2/auth?...`
URL. Open it in ANY browser, authorize, land on `antigravity.google/oauth-callback` which shows an
authorization code — paste that code back into the TUI prompt, then Enter to submit it.

```text
agy          # pty; select 1 Google OAuth -> open printed URL -> paste code
```
First-run onboarding after login: color scheme → ToS/telemetry checkbox → `[Done]` → "trust this folder".
Exit the TUI with **Ctrl+C twice** ("press ctrl+c again to exit").

(+ `~/.config/antigravity/credential-user-scope`).

```bash
agy models      # lists catalog for the signed-in plan (Google AI Pro here)
agy -p "task"   # one-shot, no PTY
```

## 3. Wire agy as a Hermes provider via the generic ACP shim  ★ key trick

Hermes ships `agent/copilot_acp_client.py` — an OpenAI-compatible shim that spawns an
**ACP** (Zed Agent Client Protocol) subprocess. It is command-configurable, so you can point
the `copilot-acp` provider at **any** ACP-speaking CLI, including `agy acp`. Proven end to end:
`initialize → session/new → session/prompt` all match (agy returns `agentInfo.name="Antigravity ACP Server"`).

Steps (no code changes):
1. Create/choose a profile, e.g. `hermes profile create antigravity --clone-from default`.
2. `hermes -p antigravity config set model.provider copilot-acp`
   `hermes -p antigravity config set model.default gemini-4-hydrogen-high`
3. In `profiles/antigravity/.env`:
   ```dotenv
   ```
4. Start/restart the gateway. Status will read `Provider: GitHub Copilot ACP` (cosmetic — it's your agy backend).

### CRITICAL gotcha — the `--gemini-dir` flag
The shim rewrites the child process `HOME` to the profile's own home
(`{HERMES_HOME}/home`, e.g. `/opt/data/profiles/antigravity/home`) via
`hermes_constants.apply_subprocess_home_env`. That hidden HOME has **no agy token**, so
`session/new` fails with `RuntimeError: Copilot ACP session/new failed: Authentication required`.
Fix: pass `--gemini-dir /opt/data/home/.gemini` in `HERMES_COPILOT_ACP_ARGS` so agy finds the token
regardless of HOME. (Alternative: symlink `.gemini`/`.config` into the profile home.)

### Routing trigger
`agent_runtime_helpers.py` routes to `CopilotACPClient` iff `agent.provider == "copilot-acp"`
or base_url starts with `acp://copilot`. So `model.provider` MUST be exactly `copilot-acp`.

### Behaviour notes
- Each turn spawns a fresh short-lived session; Hermes replays the whole transcript as one prompt,
  so conversation continuity lives in Hermes, not agy.
- The shim prepends "You are the active ACP agent backend for Hermes" and enumerates Hermes' tools;
  agy is asked to emit `<tool_call>{...}</tool_call>` blocks. For plain chat it just answers text.
- Tool permissions: `session/request_permission` is **denied** by the shim; `fs/read_text_file`
  and `fs/write_text_file` are allowed within cwd. So agy can read/write files in the workspace
  but cannot run shell commands through its own tooling under this shim.
- Model catalog (Google AI Pro): `gemini-4-hydrogen-{xhigh,high,medium,low}`, `gemini-3.8-flash-{high,medium,low}`,
  `claude-sonnet-4-6`, `claude-opus-4-6-thinking`, `gpt-oss-120b-medium`.

## 4. Gateway start / persistence (s6 container)
`hermes -p <p> gateway start` (or `gateway run`). In s6 containers a `gateway-<profile>` service dir is
registered under `/run/service/`; `gateway_state.json` records `desired_state: running` so the boot
reconciler (`hermes_cli/container_boot.py: reconcile_profile_gateways`) auto-starts it after a restart.
A "Running manually, not as a system service" status just means it was launched as a detached process
this boot; the s6 slot is already registered for next boot.

