---
name: autonomous-ai-agents
description: Delegate coding tasks to autonomous AI coding agents — Claude Code, OpenAI Codex CLI, OpenCode, and Google Antigravity CLI — via print mode, interactive TUI, or background processes, and expose them to a native desktop/mobile client (Orca ADE) when the box is remote.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [coding-agent, autonomous, delegation, claude, codex, opencode, automation]
    related_skills: [hermes-agent, kanban, planning]
---

# Autonomous AI Coding Agents

Delegate coding tasks to third-party autonomous coding agents (Claude Code, Codex CLI, OpenCode, Antigravity CLI) via the Hermes terminal. All follow the same orchestration pattern: install → auth → one-shot tasks (print mode) → interactive sessions (TUI) → PR reviews → parallel/fan-out work.

## When to Use

- User explicitly asks to use a specific coding agent (Claude Code, Codex, OpenCode, Antigravity)
- You need an external coding agent to implement, refactor, or review code
- You want long-running coding sessions with progress checks
- You need parallel task execution in isolated workdirs/worktrees
- The task is too large or complex for the current agent context

## Common Orchestration Patterns

All three agents support these patterns:

| Pattern | Description |
|---------|-------------|
| **One-shot print** | `claude -p "task"` / `codex exec "task"` / `opencode run "task"` — single command, no PTY |
| **Interactive TUI** | Start agent in terminal with `pty=true`, send prompts via submit, monitor with poll/log |
| **Background** | Start with `background=true, pty=true`, check progress, send follow-up prompts |
| **PR review** | Check out PR, run agent review, post results |
| **Parallel** | Multiple worktrees with independent agent instances |
| **Batch fixes** | One agent per issue, all running in parallel |

## Subsections

### 1. Claude Code (Anthropic)

Load `references/claude-code.md` for full details. Key points:
- **Install:** `npm install -g @anthropic-ai/claude-code`
- **Auth:** run `claude` once or set `ANTHROPIC_API_KEY`
- **Print mode:** `claude -p 'task' --allowedTools 'Read,Edit' --max-turns 10` — preferred for single tasks
- **Interactive mode:** requires tmux orchestration; handles workspace trust and permissions dialogs
- **Key flags:** `--output-format json`, `--json-schema`, `--bare`, `--worktree`, `--model`

### 2. Codex CLI (OpenAI)

Load `references/codex.md` for full details. Key points:
- **Install:** `npm install -g @openai/codex`
- **Auth:** `OPENAI_API_KEY` or OAuth login
- **Must run in a git repo** — Codex refuses to run outside one
- **One-shot:** `codex exec 'task'` with `pty=true`
- **Key flags:** `--full-auto`, `--yolo`, `--sandbox danger-full-access`

### 3. OpenCode (Provider-Agnostic)

Load `references/opencode.md` for full details. Key points:
- **Install:** `npm install -g opencode-ai@latest`
- **Auth:** `opencode auth login` — supports multiple providers
- **One-shot:** `opencode run 'task'` — no PTY needed
- **Interactive:** `opencode` with `pty=true`; exit with Ctrl+C (NOT `/exit`)
- **Key flags:** `--model`, `--agent`, `--thinking`, `--format json`

### 4. Antigravity CLI (Google, `agy`)

Terminal-first agent from Google, purpose-built for SSH/remote headless sessions. Load `references/antigravity.md` for the full recipe. Key points:
- **Install:** `curl -fsSL https://antigravity.google/cli/install.sh | bash` (downloads a SHA512-verified native binary to `~/.local/bin/agy`; adds PATH to `~/.bashrc`)
- **Auth (headless):** run `agy` with `pty=true` → pick "Google OAuth" → it prints an `accounts.google.com/o/oauth2/auth?...` URL → user authorizes in any browser → browser lands on `antigravity.google/oauth-callback` showing a code → paste code back into the TUI prompt. Token persists to `~/.gemini/antigravity-cli/antigravity-oauth-token`.
- **First-run onboarding** (after login): color scheme → ToS/data checkbox ([Done]) → "trust this folder". Drive with Enter/Tab in the TUI.
- **One-shot:** `agy -p "task"` — no PTY needed.
- **Models:** `agy models` (e.g. gemini-4-hydrogen, claude-opus-4-6-thinking, gpt-oss-120b — catalog depends on the Google plan)
- **Exit TUI:** Ctrl+C twice ("press ctrl+c again to exit")
- **ACP sub-agent:** `agy acp` = Agent Client Protocol stdio server — cleanest way to wire it into Hermes (`HERMES_COPILOT_ACP_COMMAND`) or another ACP client.
- **Key flags:** `-p/--print`, `--model`, `--effort low|medium|high|xhigh|max`, `--mode accept-edits|auto|plan`, `--sandbox`, `--dangerously-skip-permissions`

### 5. Remote / native-client access to the agent box (Orca ADE)

When the user wants the **native client** experience — desktop UI or phone app — for agents that
live on an always-on box, the answer is a client/server ADE, not more terminal plumbing. Orca
(`stablyai/orca`, MIT) is the option verified here: it ships a **headless server tarball**, its
agent picker covers Codex (usage tracking, account hot-swap), Antigravity (hooks, status, accounts)
and Hermes, and an Orca desktop client + iOS/Android remote control pair to that server over
Tailscale. Agent sessions, tabs and panes stay on the server, so a sleeping laptop or a dropped
phone connection does not kill the work.

- Full recipe, `serve` flags, pairing, networking and time-wasting pitfalls:
  `references/remote-ade-clients.md`
- One-line rule: headless `orca-server-linux-*.tar.gz` on the server (the AppImage needs `/dev/fuse`,
  usually absent on VPS), Electron app only on the laptop, and never port-forward the Orca port —
  Tailscale or SSH `-R`.
- Existing agent OAuth state (`~/.codex`, `~/.gemini`) is reused. `orca-ide account add` only accepts
  `--agent claude|codex|opencode|devin` — **Antigravity is not in that list**: its accounts are
  imported from the host's current `agy` login in the client's Settings → AI Provider Accounts.
  Verify what the host actually exposes with `orca-ide agent installed`.
- Codex account wiring — which `auth.json` Orca reads, the "`id_token` must be a non-empty string"
  deserialization quirk, the cheap `account list --json` + `codex exec` proof, and why a token copied
  from Hermes' `openai-codex` pool works today but dies at refresh: `references/orca-codex-auth.md`.
- No Tailscale and no sshd on the box? A cloudflared quick tunnel + `orca-ide pair --address
  wss://<tunnel-host>` works — but the scheme is mandatory or Orca appends the local port. Recipe and
  the pairing-link redaction trap: `references/remote-ade-clients.md`; helper:
  `scripts/orca-pair-page.py`.
- **Permanent link (not a rotating quick tunnel) and/or the phone app?** Use a Cloudflare **named**
  tunnel (`cloudflared tunnel login/create/route dns/run`) for a fixed `wss://<sub>.yourdomain.com`,
  and for Orca Mobile use `--mobile` + `--relay` (gated on `orca-ide auth login`) — the desktop
  `orca://pair` access link is **rejected** by the phone. Full end-to-end playbook (named tunnel,
  mobile relay auth flow, WS-101 verify, keepalive cron): `references/orca-mobile-relay-and-stable-tunnel.md`.
- One-shot wiring check before promising anything: `scripts/orca-wiring-probe.sh` — prints runtime
  status, `agent installed`, Codex identity + live quota, agy flags, and worktree count. Read-only;
  run it instead of re-deriving the same probes by hand.
- **"我想用 Orca 连接 codex 和 antigravity" is a work order, not a question.** Wire everything that
  can be wired headlessly, prove it with live quota + `agent installed`, then hand back only the
  human-only steps (browser device-code approval, client-UI account import) with exact link, code and
  TTL. Don't reply with an options menu and wait. For device auth: start the login in a background PTY,
  `send_message` the 9-char code the moment it appears, then poll — the user can act while the turn is
  still running.

### 5. Orca — remote client access to coding agents

Orca (stablyai/orca) is a *remote-access layer* for the same `codex` / `agy` CLIs: agent +
terminal run on a headless server; an Orca Desktop / Mobile client connects remotely. Load
`references/orca.md` for install (server tarball, no AppImage on fuse-less hosts), serving,
accounts (codex managed add; Antigravity is GUI-only), pairing, tunnels, and headless quirks.

**Biggest pitfall:** the `orca://pair?…` link gets truncated by Hermes secret redaction
when printed to tool output (`...eyJ2Ij...ifX0`). Never cat it — redirect `orca-ide pair --json`
to a file, extract `result.pairingUrl` with Python into a `.txt` (+ QR via `qrcode`), and
deliver the **files** with `MEDIA:` so the code reaches the user intact.

## Pitfalls

- **Interactive agents require PTY** — always use `pty=true` for TUI sessions
- **Go/bubbletea TUI menus need a carriage return to accept a selection** — `process(action=write, data="\n")` is ignored; send `data="\r"` (the "Enter" key). Symptom: the menu never advances even though it reports `bytes_written: 1`. Confirm progress with `process(action=log)`, not the truncated `output_preview`.
- **Git repo required** for Codex and most agent tasks
- **Cost monitoring** — set `--max-turns` / `--max-budget-usd` to prevent runaway spend
- **Don't use `/exit` in OpenCode** — it opens an agent selector; use Ctrl+C
- **Clean up tmux sessions** — `tmux kill-session -t <name>` when done
- **Path resolution** — `which -a <agent>` may reveal different binaries; pin explicit paths if needed
- **Wiring an agent CLI in as a Hermes chat backend** (`copilot-acp` shim) is a *different* chain from
  driving it from the terminal: the CLI must be on `PATH` or given as an absolute path in
  `HERMES_COPILOT_ACP_COMMAND`, its token dir must be passed explicitly (`agy --gemini-dir …`, which
  is valid only for the `acp` subcommand), and the vars must sit in the **global** `$HERMES_HOME/.env`
  — a profile's own `.env` is not re-read when the dashboard switches profiles. Recipe + diagnosis:
  `hermes-multi-profile` skill, `references/profile-env-loading-gotchas.md`.
- **Prove the CLI works standalone before touching Hermes config**: `HOME=<cli_home> <cli> -p "reply PONG"`
  and `<cli> models` to confirm the model slug exists. "It has no network" from the user is usually
  an auth-dir or env-var problem downstream.
- **"Remote access feels bad" is a requirements question, not a transport question.** Ask what is
  actually missing — diff review, approval prompts, session list, push notifications, key bar —
  before installing anything; that decides SSH+tmux vs an ADE vs a web terminal.
- **`pkill -f "<pattern>"` can match the shell running it** and returns exit `-15`, which looks like
  a random crash. Use a narrower pattern (e.g. `pkill -f "orcad/out/cli"`) or kill by PID.
- **Two different "pairing codes" get confused.** The ~450-char `orca://pair?…` environment link
  is the one that gets redacted/truncated; the Codex device code is 9 characters
  (`codex login --device-auth`, 15-min TTL). When a user reports a truncated code, establish which
  one before rebuilding the auth flow.
- **"It works now" is not "it's wired".** OAuth refresh tokens are single-use, so two consumers of the
  same Codex token (Hermes pool + Orca runtime home) authenticate fine today and kill each other at
  expiry. Decode `exp` from the access token and state the breakage date; prefer a separate
  `orca-ide account add` session. Full analysis: `references/orca-codex-auth.md`.
- **Orca CLI from a Hermes background/PTY shell needs an explicit `PATH`.** Those shells start with
  `/usr/local/bin:/usr/bin:/bin:...` only, so `orca-ide account add --agent codex` dies with
  `Could not launch 'codex' ... (spawn codex ENOENT)` even though `command -v codex` works in an
  interactive call. Prefix `export PATH="$HOME/.npm-global/bin:$HOME/.local/bin:$PATH"`. Check what
  the running `orcad` sees via `/proc/<pid>/environ` before blaming the install.
- **Orca launches need a registered repo, not just a directory.** `--worktree path:<dir>` only matches
  workspaces Orca knows about: `repo add --path <dir>` first, then `worktree create` / `agent launch`,
  then confirm with `agent list --json`. A failed create can report
  `agent_session_operation_unknown` (retrySafe) while leaving nothing behind. Undocumented-but-real
  subcommands (`repo add`, `agent launch/read`, `worktree create`) come from
  `orca-ide agent-context --json` — the ~419-command schema, not `--help`.
- **Mobile vs desktop pairing links are NOT interchangeable.** `orca-ide pair` (no `--mobile`, `scope:
  runtime`) yields an `orca://pair` access link the **desktop** accepts but Orca Mobile **rejects**
  ("此链接适用于其他 Orca 应用…运行 `orca pair --mobile`"); the phone has no "Add server" field — it
  only scans a `--mobile` QR, whose default `connectionMode: local-only` is LAN-only. Cross-internet
  mobile needs `--mobile --relay`, gated on `orca-ide auth login` (Orca-account device-code: URL +
  short code, approved in a browser). For a permanent link use a Cloudflare **named** tunnel, not a
  quick tunnel. Playbook: `references/orca-mobile-relay-and-stable-tunnel.md`.
- **`cronjob` schedule `"5m"`/`"every 5m"` becomes a ONE-SHOT** (`repeat: once`) — it fires once and
  stops. Use a cron expression (`*/5 * * * *`) to get `repeat: forever`, and verify with
  `cronjob action=list` before trusting a recurring watchdog/task.

