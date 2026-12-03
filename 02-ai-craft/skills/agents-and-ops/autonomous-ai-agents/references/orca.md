# Orca — remote client access to Codex / Antigravity (headless VPS server + pairing)

Orca (stablyai/orca, MIT, ~v1.4.279) gives a **native-client / mobile-remote** experience
for coding agents: the agent + terminal run on a headless server, and a Desktop or Mobile
Orca client on your phone/laptop connects to it. Different product from Hermes' own web
dashboard — it is the "remote IDE" layer for the same underlying `codex` / `agy` CLIs.

## Install (headless, no /dev/fuse → use the server tarball, NOT AppImage)

```bash
mkdir -p /opt/data/orca-server && cd /opt/data/orca-server
curl -sL -O https://github.com/stablyai/orca/releases/download/v<ver>/orca-server-linux-x64.tar.gz
curl -sL -O https://github.com/stablyai/orca/releases/download/v<ver>/orca-server-sha256sums.txt
sha256sum -c orca-server-sha256sums.txt && tar -xzf orca-server-linux-x64.tar.gz
./orca-server-<ver>-linux-x64/bin/orca-ide --version
```

## Run the server

```bash
export PATH=/opt/data/home/.npm-global/bin:$PATH   # so orca finds codex on PATH
./bin/orca-ide serve --port 6769 --bind 127.0.0.1 --pairing-address <advertised> --mobile-pairing
```
`--pairing-address` only changes the **client-advertised** address (use a reachable LAN /
Tailscale / reverse-proxy / tunnel host). `--bind` is the listen interface. A terminal
daemon (daemon-v62) keeps terminals alive across server restarts. Check readiness:
`orca-ide status` → `runtimeState: ready`, `runtimeConnectionState: connected`.
Agents auto-detected: `orca-ide agent installed` lists `codex` + `antigravity`.

## Accounts (codex / antigravity)

- **Codex managed account**: `orca-ide account add --agent codex` runs a device-auth flow.
  Alternative quick path: copy an existing Hermes/openai-codex OAuth token into BOTH
  `~/.codex/auth.json` and `~/.config/orca/codex-runtime-home/home/.codex/auth.json`
  (chmod 600). Hermes' pool has no `id_token`; codex serde needs a non-empty `id_token`,
  so inject a placeholder string (email then shows blank, but auth/quota work). This works
  will then race the real owner. Prefer a separate device-auth for a durable setup.
- **Antigravity managed account is GUI-only.** There is NO `account add --agent antigravity`.
  Orca saves Antigravity accounts from the *current `agy` login* inside the client GUI:
  (`~/.gemini/antigravity-cli/`), so this needs no re-auth — but it cannot be done from the
  headless CLI. `chatUsesAgy=true` / `chatAgySignedOut=false` means agy is usable even
  before the managed-account row exists.

## Pairing a remote client (THE redaction pitfall)

Generate an access link **without restarting**:
```bash
orca-ide pair --address wss://<tunnel-host> --json > /opt/data/orca-pair/pair.json 2>&1
orca-ide pair --mobile --address <addr> --json   # phone QR variant
```
Result JSON: `result.pairingUrl` (the `orca://pair?…` link, ~488 chars),
`result.endpoint` (advertised wss host), `result.available`, `result.scope` (e.g. `runtime`),
`result.webClientUrl` (usually **null** — no web client bundle, so a local client IS required).

printed into tool output / `read_file` is truncated to `...` first-last form
(`orca://pair?…`), which is unusable. DO NOT cat or print the link.
Workaround that works end-to-end:
1. Redirect `orca-ide pair --json` output straight to a file (Orca writes real bytes; redaction
   only affects what returns to the agent's context).
2. With a short Python snippet, read `result.pairingUrl` and write it to a plain `.txt`, and
   render a QR with the `qrcode` lib → `pair_qr.png`. Print only `link_len` and the (safe)
   endpoint host, never the code.
3. Deliver the **files** to the user with `MEDIA:/path/pair_qr.png` + `MEDIA:/path/pair_link.txt`.
   The platform sends the file bytes intact; the secret never passes through the agent context.

An unused offer is **reused** (not single-use like a device code) until `--rotate`. After a
server restart it can't be reprinted — a new offer is minted.

Client side: install Orca Desktop → `Settings → Remote Orca Servers → Add Server` → paste the
`orca://pair?…` link (or scan the QR with Orca Mobile).

## Exposing 6769 remotely (tunnel)

Quick tunnel: `cloudflared tunnel --url http://127.0.0.1:6769`. Because the tunnel terminates
on **loopback**, orcad sees the client as localhost → passes its public-address policy without
`--allow-public`. Set `--address wss://<tunnel-host>` when pairing so the link dials the tunnel.
The trycloudflare URL is ephemeral: the pairing link embeds it, so keep the tunnel alive or
re-pair (`pair --address <new-host>`).

## Register a project so the client has something to open

```bash
orca-ide repo add --path /abs/path --kind git|folder --json     # git needs a git repo
orca-ide host list        # shows "local  this machine (...)  linux"
```
`repo add` registers into the graph; after that `repo list` and the client sidebar show it.

## Headless quirks (do not misread as "broken")

- `orca-ide status` → `desktopWindowStatus: blocked`, `degraded: browser automation has no
  backend` (no Chromium on the box). Terminal, chat, and diff panels all work; only Orca's
  **browser panel** needs a Chromium/desktop app.
- `orca-ide worktree ps` in a headless CLI query returns `omittedHostIds: ["local"]` and may
  show `worktrees: []` even when repos exist — the local host is excluded from that query
  scope, not missing. Use `host list` / `repo list` to confirm, and let the GUI client create
  worktrees. `worktree create` from CLI may return `agent_session_operation_unknown`.

