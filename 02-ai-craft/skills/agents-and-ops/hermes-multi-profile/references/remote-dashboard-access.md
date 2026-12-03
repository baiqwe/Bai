# Remote web access to the Hermes dashboard (browser, securely)

Goal: reach `hermes dashboard` (default `127.0.0.1:9119`) from a browser on another machine,
with a password, when the box has **no SSH** (common for container/VPS deploys).

The dashboard is a full web UI: **Chat, profile switcher, sessions, model switching, API-key
editing**. Switching profile in the UI lets you chat, in a browser, with any profile's agent
(e.g. a Codex profile or an Antigravity ACP profile) — this is the unified control surface,
not a per-bot UI.

## Architecture that works

```
browser --HTTPS--> cloudflared quick tunnel --> Caddy (HTTP basic_auth :9120) --> dashboard (:9119, bound loopback)
```
Keep the dashboard on loopback; add auth at the proxy. `cloudflared tunnel --url http://127.0.0.1:9120`.

## Auth-gate reality (why you must auth at the proxy)

`hermes_cli/web_server.py: should_require_auth(host, allow_public)` — Hermes only engages its
own dashboard auth gate when the bind host is **non-loopback** AND not `--insecure`. In the
tunnel architecture, requests arrive at the dashboard from loopback (the tunnel/proxy
terminates locally), so the Hermes gate stays OFF. Therefore put the password on the **proxy**
(Caddy `basic_auth`), not on Hermes. Do not `--insecure`-expose the dashboard port directly —
it holds API keys and bot tokens.

## Caddyfile (the exact working shape)

```
http://:9120 {
	bind 127.0.0.1
	basic_auth {
		admin <bcrypt-hash>   # caddy hash-password --plaintext '<pw>'
	}
	reverse_proxy 127.0.0.1:9119 {
		header_up Host 127.0.0.1:9119
		header_up Origin http://127.0.0.1:9119
	}
}
```

Three non-obvious requirements, each cost a debugging round:

1. **`http://` scheme on the site address.** A bare `:9120` makes Caddy enable
   `auto_https` (HTTP→HTTPS redirect) and every plain request returns **400 Bad Request**.
   Prefix `http://` to force plain HTTP. `bind 127.0.0.1` keeps it loopback-only while the
   `http://:9120` address still matches **any** Host header.
2. **`header_up Host 127.0.0.1:9119`.** The dashboard binds loopback and its host guard
   (`_is_accepted_host`) only accepts loopback host values; the browser sends the tunnel
   domain as Host, which gets rejected otherwise (empty/400 responses).
3. **`header_up Origin http://127.0.0.1:9119` — the fix for "chat keeps reconnecting /
   session end".** Dashboard chat is `WebSocket` over `/api/ws` and `/api/pty`. The WS guard
   `_ws_host_origin_reason` validates BOTH `Host` **and** `Origin` against the bound host
   (FastAPI HTTP middleware doesn't run for WS routes, so the check is repeated in the
   handler). Browser `Origin` = `https://<tunnel-domain>` → `origin_mismatch` → upgrade
   refused → the SPA loops "reconnect"/"session end". Rewriting `Origin` to the loopback
   origin makes the guard pass.

## Verify (curl ladder)

```bash
curl -s -o /dev/null -w '%{http_code}' $U/                 # 401 (no auth)
curl -s -o /dev/null -w '%{http_code}' -u "$A" $U/         # 200 (panel)
curl -s -u "$A" $U/api/status                              # JSON
curl -s --http1.1 -o /dev/null -w '%{http_code}' -u "$A" \
  -H 'Upgrade: websocket' -H 'Connection: Upgrade' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' -H 'Sec-WebSocket-Version: 13' \
```
101 = WS accepted (curl then hangs = held socket, exit 28 is fine). Test `/api/pty` (Chat
tab) and `/api/ws`, not just HTTP `/`.

## Notes

- trycloudflare quick tunnel = ephemeral URL, no account, no inbound port; fine for a trial.
  For a stable URL + real login use a named Cloudflare tunnel + Cloudflare Access.
- The chain dies if `caddy` or `cloudflared` processes stop; for persistence wrap both as a
  supervised service (s6 slot / systemd) or a `setsid` start script with a lockfile.
- Basic-auth password stored plaintext only for hashing at setup; keep the file chmod 600.

