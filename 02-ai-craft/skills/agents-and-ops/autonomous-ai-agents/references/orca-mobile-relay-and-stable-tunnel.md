# Orca permanent remote access: named tunnel + mobile relay + keepalive

Turns the rotating `cloudflared` quick-tunnel pairing into a **permanent, self-healing**
remote-access link that survives a VPS restart and works from the phone on 4G/5G *and* the
desktop client. This is the "durable tunnel/domain" follow-on promised by
`remote-ade-clients.md` (Networking item 4).

## Part 1 — Stable link: a Cloudflare **named** tunnel (fixed `wss://` domain)

Prereqs: a domain whose nameservers point at Cloudflare. When `dig`/`nslookup` are absent, an
`A`/`AAAA` resolving into Cloudflare's `2606:4700::/32` range is a strong "it's on Cloudflare"
tell. The device login is headless-friendly (prints a URL the user opens in any browser).

```bash
export HOME=/opt/data/home            # the dir whose .cloudflared/ will hold cert.pem

cloudflared tunnel login              # prints https://dash.cloudflare.com/argotunnel?… user picks the zone, approves → cert.pem written
cloudflared tunnel create orca-vps    # prints tunnel UUID + writes ~/.cloudflared/<uuid>.json
cloudflared tunnel route dns orca-vps orca.example.com

# ~/.cloudflared/config.yml:
#   tunnel: <uuid>
#   ingress:
#     - hostname: orca.example.com
#       service: http://127.0.0.1:6769
#     - service: http_status:404

cloudflared tunnel --config /opt/data/home/.cloudflared/config.yml run orca-vps   # background=true
```

Health = **four** `Registered tunnel connection connIndex=0..3 ... protocol=quic` lines in the
run log (multi-edge redundancy — this is *why* it is stable vs a quick tunnel). `GET
https://orca.example.com/` returning **404 is NORMAL** (orcad has no `/` route) — it proves the
tunnel reaches orcad. A Cloudflare `502`/`1033` would mean it does not.

> A quick tunnel (`cloudflared tunnel --url ...trycloudflare.com`) changes URL every restart.
> Only use it for a one-off pairing window; for "keep this link forever" use a named tunnel as
> above.

## Part 2 — Generate the RIGHT pairing link per client type (CRITICAL)

There are **two different link types**. Send the wrong one and the client rejects it:

| Client | Command | `result.endpoint` | `connectionMode` | `orca://pair` accepted? |
|---|---|---|---|---|
| **Orca Desktop** (add remote server) | `orca-ide pair --address https://orca.example.com --rotate --json` | `wss://orca.example.com` | `None` | **YES** — paste in Settings → Remote Orca Servers → Add Server |
| **Orca Mobile** (phone) — LAN | `orca-ide pair --mobile --address https://orca.example.com --rotate --json` | `wss://…` | `local-only` | NO |
| **Orca Mobile** — over internet | `orca-ide pair --mobile --relay --rotate --json` | relay | `automatic` | NO |

**Pitfall that cost a whole session:** a *desktop access link* (`orca-ide pair` **without
`--mobile`**, `scope: runtime`) is accepted by the desktop client but **REJECTED by Orca Mobile**:
the phone shows *"此链接适用于其他 Orca 应用…请扫描电脑上 设置→移动端 中的二维码，或在服务器上运行
`orca pair --mobile`"*, and the mobile Settings screen has **no** "Add server" field at all — it can
only scan a `--mobile` QR. Do not hand a `scope: runtime` link to a phone user.

**`--address` scheme is mandatory.** Bare host → Orca appends the server's local port and emits
`ws://host:6769`, which is dead through a tunnel that only serves 443. Pass `https://host` or
`wss://host` → `endpoint` becomes `wss://host`. Always assert `result.endpoint` starts with
`wss://` and has **no `:6769`**.

**`--rotate` invalidates earlier offers** (already-paired clients keep access, but un-paired links
die). While iterating on the address, rotating each time kills the link you just made — settle the
correct `--address` first, `--rotate` **once** at the end.

**Pairing URLs are 450–680 chars and get redacted** in tool output. Generate to a JSON file,
extract `result.pairingUrl` with Python into a `.txt`, render a QR (`. /tmp/qrvenv/bin/activate;
qrcode.make(pu).save(...)` after `uv pip install qrcode[pil]`), and deliver the **files** via
`MEDIA:`.

## Part 3 — Mobile over the internet needs RELAY (the tunnel alone is not enough)

- `--mobile` default `connectionMode = local-only` → same-LAN / tailnet only. On 4G/5G it fails
  **even though** the QR carries a public `wss://` endpoint.
- Cross-internet mobile requires `--relay`, which is gated on the host being signed into an Orca
  account:

```bash
orca-ide auth login     # device-code flow: prints https://login.onorca.dev/v1/server-sign-in/verify?…
                        # and a short code like NRJB-RFHB (background PTY; send the URL+code to the
                        # user immediately, then poll). User signs in (free account ok), confirms the
                        # SAME code, and Approves — nothing is pasted back.
orca-ide auth status    # -> "Signed in as <email>"
orca-ide pair --mobile --relay --rotate --json   # -> connectionMode: automatic
```

- `automatic` = try LAN first, auto-fall-back to the Orca relay (`relay.onorca.dev`). The QR now
  embeds a `relay` block; its base64 `code` decodes (urlsafe) to
  `{v, endpoint, deviceToken, publicKeyB64, pairedDeviceId, scope, relay}`. The end-user's phone
  should ideally sign into the **same** Orca account.

## Part 4 — Verify BEFORE handing over (WS 101 probe)

A 404 on `GET /` proves routing but **not** websocket. Probe the upgrade; only tell the user "it's
live" after `101`:

```python
import socket, ssl, base64, os
h = "orca.example.com"; k = base64.b64encode(os.urandom(16)).decode()
req = f"GET / HTTP/1.1\r\nHost: {h}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n" \
      f"Sec-WebSocket-Key: {k}\r\nSec-WebSocket-Version: 13\r\n\r\n"
s = ssl.create_default_context().wrap_socket(socket.create_connection((h, 443), timeout=10), server_hostname=h)
s.sendall(req.encode()); print(s.recv(512).decode("latin1").split("\r\n")[0])   # want: HTTP/1.1 101 Switching Protocols
s.close()
```

## Part 5 — Keepalive so the kept link survives restart

A harmless `*/5` watchdog cron restarts orcad + tunnel if they die and stays **silent when healthy**
(ideal `no_agent` job: empty stdout = no delivery).

`~/.hermes/scripts/orca_keepalive.sh` (chmod +x):
```bash
#!/usr/bin/env bash
export HOME=/opt/data/home
export PATH=/opt/data/home/.npm-global/bin:/usr/local/bin:/usr/bin:/bin:$PATH
pgrep -f "orcad-server.js" >/dev/null || {
  ( cd /opt/data/orca-server && setsid nohup ./orca-server-*-linux-x64/bin/orca-ide serve \
      --port 6769 --pairing-address 127.0.0.1 --mobile-pairing >>"$LOG/orcad.out" 2>&1 & ); started="$started orcad"; }
pgrep -f "run orca-vps" >/dev/null || {
  ( cd /opt/data/bin && setsid nohup ./cloudflared tunnel --config "$HOME/.cloudflared/config.yml" \
      run orca-vps >>"$LOG/cf-run.log" 2>&1 & ); started="$started cloudflared"; }
[ -n "$started" ] && echo "🔧 Orca keepalive restarted:$started $(date -u +%FT%TZ)"
```

Cron: `no_agent=true`, `script=orca_keepalive.sh` (must live under `~/.hermes/scripts/`, filename
only), `schedule=*/5 * * * *`.

> **CRON SCHEDULE QUIRK:** `schedule="5m"` or `"every 5m"` collapses to a **one-shot** (`repeat:
> once`) — it fires once and stops. Use a cron expression `*/5 * * * *` to get `repeat: forever`.
> Confirm with `cronjob action=list` that the job shows `repeat: "forever"`, not `"once"`.

## Part 6 — Cleanup once the named tunnel is stable

- Redundant now: quick tunnels to `6769` (often several dupes) and any `6770` pairing-page tunnel.
  Kill by **exact PID** — both the `bash -lic` wrapper *and* its cloudflared child. Keep the named
  `run orca-vps` tunnel, orcad, the daemon, and any **live** agent session (`orca-provider-exec …
  agy acp`).
- **Never `pkill -f cloudflared`** broadly — it hits the named tunnel you want to keep. Enumerate
  with `ps -eo pid,ppid,args | grep "cloudflared tunnel"` and kill selected PIDs.
- If the Hermes web dashboard was exposed through its own quick tunnel + Caddy, that is a *separate*
  subsystem (not the Orca link). Per user instruction "keep only the phone+computer link", kill the
  dashboard tunnel + Caddy but leave the internal `hermes dashboard` process running; note it's one
  command to restore.

## Artifacts on bai's VPS (2026-11)
- Tunnel `orca-vps` → `wss://<ORCA_TUNNEL_DOMAIN>`; `<OWNER_TUNNEL_ROOT_DOMAIN>` on Cloudflare.
- Config `~/.cloudflared/config.yml`, creds `~/.cloudflared/<uuid>.json`, cert `~/.cloudflared/cert.pem`.
- Orca account `<OWNER_EMAIL>` signed in → mobile `--relay` = `automatic`.
- Keepalive cron `*/5 * * * *`, `no_agent`, `~/.hermes/scripts/orca_keepalive.sh`.
- Pairing files: `/opt/data/orca-pair/pair_link_DESKTOP.txt`, `pair_link_MOBILE.txt`, `*_qr.png`.

