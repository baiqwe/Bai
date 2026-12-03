# Remote / native-client access to CLI agents (Orca ADE)

Solves a different problem from "drive the CLI from a terminal": the agents live on an
always-on box, and the user wants the **native client experience** (desktop UI, phone app)
instead of talking to them through a chat bot. Terminal plumbing (tmux + SSH) gives a real
TUI but no diff view, no session list, no push notifications.

## Option matrix (pick before installing anything)

| Option | Native feel | Codex | Antigravity | Phone | Notes |
|---|---|---|---|---|---|
| **Orca ADE + Remote Server** | ★★★★★ | deep (usage, hot-swap) | auto-setup, hooks, status, accounts | iOS/Android app, Beta | MIT, free; client/server split; agent picker also lists Hermes/Claude/OpenCode |
| Tailscale + SSH + tmux/mosh (Blink, Termius) | ★★★★ (real TUI) | ✔ | ✔ | ✔ | Zero middleware, no session UI, no diffs |
| ttyd / code-server in browser | ★★★ | ✔ | ✔ | ✔ (browser) | Single static binary, works without root |
| Claude Code built-in Remote Control | ★★★★ | ✘ | ✘ | ✔ | Claude only |
| CodeAgent Mobile | ★★★ | ✔ | ✘ | ✔ | Codex only |
| Cosyra | ★★★★ | ✔ | ✔ | ✔ | Managed cloud container, paid |
| RustDesk / full desktop | ★★ | ✔ | ✔ | ✔ | Kills a small VPS; only for GUI apps like Antigravity IDE |

## Orca headless server — verified recipe (v1.4.279, Debian 13, no root, no FUSE)

```bash
# 1. Get the SERVER tarball, not the AppImage.
#    AppImage needs /dev/fuse; most VPS/containers don't have it.
curl -s https://api.github.com/repos/stablyai/orca/releases/latest \
  | python3 -c "import json,sys;d=json.load(sys.stdin);print(d['tag_name']);[print(a['name'],a['browser_download_url']) for a in d['assets'] if 'server' in a['name']]"

mkdir -p /opt/data/orca-server && cd /opt/data/orca-server
curl -sL -O https://github.com/stablyai/orca/releases/download/v<VER>/orca-server-linux-x64.tar.gz
curl -sL -O https://github.com/stablyai/orca/releases/download/v<VER>/orca-server-sha256sums.txt
sha256sum -c orca-server-sha256sums.txt   # x64 line only; arm64 line fails harmlessly if absent
tar -xzf orca-server-linux-x64.tar.gz
./orca-server-<VER>-linux-x64/bin/orca-ide --version

# 2. Run headless (foreground; prints endpoint + pairing link/QR)
  ./bin/orca-ide serve --port 6768 --pairing-address <tailscale-ip> --mobile-pairing
```

### serve flags that matter

| Flag | Behaviour |
|---|---|
| `--port` | Default 6768; picks another port if taken **unless** `--port` is passed explicitly (then it errors) |
| `--bind` | `127.0.0.1`, a Tailscale IP, or `0.0.0.0`. Default is `0.0.0.0` — lock it down |
| `--pairing-address` | Only the address advertised to clients. Must be reachable from the client |
| `--mobile-pairing` | Prints a mobile QR/link. **Requires `--bind 0.0.0.0` or no `--bind`** — a narrower bind exits 1 with `needs --bind 0.0.0.0` |
| `--no-pairing` | Boot without an offer (good for smoke tests) |
| `--allow-public` / `--refuse-public` | Default **refuses** public addresses. Only localhost, RFC1918 LAN, and Tailscale 100.64/10 are accepted |
| `--grant-desktop-control` | Off by default — without it a paired client can open terminals but not drive the desktop |

Health signals in the startup log (all should appear):

```
[serve] running on orcad ...
[orcad] orcad is bound to 0.0.0.0 and is reachable from the network
Orca server ready
Terminal daemon: live — PTY self-test passed (pty-spawn: healthy); terminals survive an orcad restart: yes
```

`orca-ide status` reports app/runtime readiness. `GET /` returns 404 — that is normal, not a failure.

### Accounts on a headless host

The remote client disables "Add account", so register agents from the server shell — but check the
actual provider list first:

```bash
orca-ide agent installed            # what CLIs this host offers, and the IDs --agent takes
orca-ide account list               # managed accounts + whether a `system` default exists
orca-ide account add --agent codex  # only claude|codex|opencode|devin are accepted
```

Prefix `export PATH="$HOME/.npm-global/bin:$HOME/.local/bin:$PATH"` when invoking from a Hermes
background/PTY shell — those start with a minimal PATH and `account add` fails with
`spawn codex ENOENT` even though `codex` exists. `orcad` itself normally has the npm-global dir.

`account list --json` also tells you whether Antigravity is already usable **without** a managed
account — read `antigravity.chatUsesAgy`, `chatAgySignedOut`, `chatAgyVersion`, and
`currentAccount.identityKnown`:

```
antigravity: {accounts: [], activeAccountId: null, currentAccount: {email: null, subject: null,
              authMethod: "consumer", identityKnown: false},
              chatUsesAgy: true, chatAgySignedOut: false, chatAgyVersion: "1.5.18"}
```

`chatUsesAgy: true` + `chatAgySignedOut: false` means Orca will drive the host's existing `agy`
login (`~/.gemini/antigravity-cli/antigravity-oauth-token`, small JSON with a `token.access_token`).
`identityKnown: false` / blank email is **cosmetic**, not a blocker — don't rebuild the Google login
over it. A managed entry (for multi-account switching) still has to be saved in the client UI.

- **Codex** — `account add --agent codex` runs `codex login` device authorization; the browser step
  can be completed from any machine. Orca then keeps the token in a managed account.
- **Antigravity** — *not* an `account add` provider. Its accounts are saved from the host's current
  `agy` login in the client's **Settings → AI Provider Accounts**, so `agy models` succeeding on the
  box is the precondition. `account list` printing "No managed Antigravity accounts." with **no**
  `system` line means there is no default either — the UI import is required, a CLI login is not
  enough on its own.
  supported drop-in for the Codex CLI: it stores `access_token` + `refresh_token` but no
  `id_token`/`account_id`. It *can* be synthesized into a working `~/.codex/auth.json` (placeholder
  `id_token`, `account_id` from the JWT claim) — but that shares one single-use refresh token, so
  whichever side refreshes first logs the other out at expiry. Use device auth for a durable setup;
  paths, schema, proof commands and the expiry math: `references/orca-codex-auth.md`.

Agent OAuth state already on the box is reused (`~/.codex`, `~/.gemini`), so an existing
Codex/Antigravity login usually needs no re-auth.

### Client side

- **Desktop**: Orca Electron app (macOS/Windows/Linux, `brew install --cask stablyai/orca/orca`)
  → Settings → Remote Orca Servers → Add Server → paste pairing link. Full UI: worktrees,
  Monaco, diffs, per-worktree browser.
- **Mobile**: Orca Mobile (App Store / Google Play / APK) → Pair → paste code/QR.
  Explicitly a **remote control, not an editor**: agent list across hosts, scrollback,
  Chat UI composer, approve prompts, diff review + stage/commit, file tree, push notifications.
  **The phone can ONLY pair by scanning an `orca-ide pair --mobile` QR** — a desktop `orca://pair`
  access link is rejected ("此链接适用于其他 Orca 应用…运行 `orca pair --mobile`"), and the mobile
  Settings has no "Add server" field. `--mobile` defaults to `local-only` (LAN/tailnet); over
  4G/5G it needs `--mobile --relay`, gated on `orca-ide auth login`. Full recipe:
  `references/orca-mobile-relay-and-stable-tunnel.md`.
- Sessions, tabs, panes live on the server: laptop sleep / phone disconnect does not kill agents.

## Networking

1. **Tailscale, preferred.** Orca puts the `100.x` address first in its picker. Without root,
   install the userspace build (`tailscaled --tun=userspace-networking`) — no `/dev/net/tun` needed.
2. **SSH `-R 6769:127.0.0.1:6769`** from laptop to server, then pair to `127.0.0.1:6769`.
   Acceptable fallback, but the docs warn `127.0.0.1` is server-local, so verify the client
   actually dials the forwarded port rather than trusting the address field.
3. **Never port-forward 6769 to the internet.** The pairing URL is a credential; the docs say so
   explicitly. If forced, `--allow-public` + a firewall allowlist + rotate grants afterwards.
4. **Cloudflared quick tunnel — the only path when there is neither Tailscale nor sshd** (container
   without `sshd`, no root, no `/dev/net/tun`). Verified working:

   ```bash
   cloudflared tunnel --url http://127.0.0.1:6769 --no-autoupdate   # background=true
   # → https://<random-words>.trycloudflare.com

   orca-ide pair --address wss://<random-words>.trycloudflare.com --rotate --json
   # result.endpoint = wss://<host>   ← correct, no port appended
   ```

   Two things make or break it:
   - **Pass the scheme in `--address`.** With a bare hostname Orca appends the server's local port
     and emits `ws://host:6769`, which cannot work through a tunnel (443 only). Use `wss://host`
     (serve's own help shows `--pairing-address wss://sandbox.example.com` as the reverse-proxy
     form).
   - **The public-address guard does not bite.** cloudflared dials from `127.0.0.1`, so the server
     sees a loopback peer even though the client is on the internet. No `--allow-public` needed.

   The quick tunnel URL changes every restart, so re-run `pair --rotate` after any restart and
   invalidate the old link. Treat the tunnel lifetime as the pairing window: `pair --rotate`, let the
   user connect, then kill the tunnel and serve with a durable tunnel/domain — see
   **`references/orca-mobile-relay-and-stable-tunnel.md`** for the Cloudflare **named**-tunnel recipe
   (fixed `wss://<sub>.yourdomain.com`), the mobile `--mobile --relay` auth flow, and a `*/5`
   keepalive cron so the link survives restarts.

5. **Delivering a 450-char `orca://pair?…` link is its own problem.** Hermes' secret redaction
   rewrites long base64 blobs in tool output to `eyJ2Ij...ifX0`, so the link cannot be copied out of
   a terminal result — and a truncated code fails silently in the client. Workaround that works:
   generate the link in JSON on disk, render a tiny HTML page whose `<a href>` is the full link, and
   serve it (second tunnel) so the user clicks *Open in Orca*; keep a textarea copy as fallback.
   `scripts/orca-pair-page.py` does both steps.

## CLI surface worth knowing (server side)

```bash
orca-ide status                 # runtime/graph readiness; "Browser automation has no backend" is fine headless
orca-ide agent installed        # agent IDs usable with --agent (e.g. codex, antigravity)
orca-ide agent launch --agent codex --model <id> --effort high \
        --surface chat|terminal --prompt "..." --worktree path:/repo --json
orca-ide agent list / agent read --json / agent show     # inspect sessions from a shell
orca-ide search "query"         # full-text across agent sessions on this host
orca-ide environment add --name <n> --pairing-code orca://pair?…   # reverse direction: this box dials another Orca
```

`agent launch` without `--worktree` uses the workspace containing the current directory, so `cd` into
the repo (or pass `--worktree path:…`) before launching.

**Both `agent launch` and `worktree create` require a workspace Orca already knows about.** A bare
folder is not enough: `--worktree path:/some/dir` returns `selector_not_found`, and
`worktree create --repo path:/some/dir` can return `agent_session_operation_unknown`
(`retrySafe: true`, with a `recoveryCommand`) while leaving `worktree ps` and `agent list` empty.
Register the project first, then create/launch:

```bash
orca-ide repo add --path /path/to/repo            # make Orca aware of the folder
orca-ide worktree create --repo path:/path/to/repo --name demo \
        --agent codex --prompt "reply OK" --surface terminal --setup skip --json
orca-ide agent list --json                        # confirm a session actually exists
```

`worktree ps --json` / `agent list --json` report `hostScope.omittedHostIds: ["local"]` on a headless
host — that is normal, not an error; judge by `totalCount` / `agents[]`.

**Discovering the CLI surface beyond `--help`:** `orca-ide agent-context --json` emits the full
machine-readable schema (v1 at time of writing: ~419 `commands[]`, each with `command`, `path`,
`flags`, `usage`, `examples`, `notes`). It is how you find real commands that the top-level help
omits — `repo add`, `agent launch/read/show/list`, `worktree create/ps/rm`, `account select/rm`.
Parse it instead of guessing subcommands.

## Pitfalls that cost time here

- **`pkill -f "orca-ide serve"` kills your own shell** — the pattern matches the shell command
  string you just ran, so the terminal call dies with exit `-15` and looks like a mystery crash.
  Use `pkill -f "orcad/out/cli"` or kill by PID from `ps aux | grep -F orcad`.
- **Trailing `&` in a foreground terminal call is rejected**; launch long-lived servers with
  `background=true` (Hermes) or a `setsid nohup … < /dev/null` start script for cron/@reboot.
  A server started under a background bash session dies when that session is reaped.
- **Don't run the Electron desktop app on the server** to "get the GUI". `orca serve` uses the
  bundled Node runtime (`orcad`) at ~100 MB RSS; the Electron build adds hundreds of MB and
  needs a display. Headless server + desktop client on the laptop is the intended split.
- **Small VPS (≤4 GB RAM)**: fine for `orcad` + one or two agents; enable Orca's agent
  hibernation before fanning out many parallel worktrees.
- `--mobile-pairing` printing a QR then exiting is a **flag conflict**, not a crash — read the
  one-line error before assuming the binary is broken.
- **Reading a background process's output via `/proc/<pid>/fd/2` blocks.** `grep … /proc/41840/fd/2`
  never returns (hit the 180 s terminal timeout) because the fd is an open pipe with no EOF. Use
  `process(action='log', limit=40)` instead; the quick-tunnel URL is in the first few lines.
- **`pair` output is ~450 chars of base64 and gets redacted in tool output** (see Networking item 5).
  Never hand the user a link you only saw through a redacted tool result — generate it to a file and
  serve/render it, and confirm `len(pairingUrl)` from the file rather than eyeballing the string.
- **"Account wired" ≠ "agent can launch."** They are two independent layers: (1) `auth.json` /
  managed account resolvable, proven by `account list --json` showing identity + live
  `rateLimits`; (2) an Orca-registered repo/worktree to launch into, proven by non-empty
  `worktree ps`. A host can be fully authenticated and still fail every launch with
  `selector_not_found` / `agent_session_operation_unknown`. Verify both before telling the user
  it's done.

## Installed on bai's Seoul VPS (2026-11)

- Server: `/opt/data/orca-server/orca-server-1.4.279-linux-x64/bin/orca-ide`
- `codex` = `/opt/data/home/.npm-global/bin/codex` (@openai/codex 0.172.0) — **not on PATH**
- `agy` = `/opt/data/home/.local/bin/agy` (1.5.18) — **not on PATH**
- Host: Debian 13, uid 10000, **no sudo**, no `/dev/fuse`, 3 GB RAM, 25 GB free
- Consequence: any recipe needing `apt install` or AppImage must be replaced with a
  userspace/static-binary path.

