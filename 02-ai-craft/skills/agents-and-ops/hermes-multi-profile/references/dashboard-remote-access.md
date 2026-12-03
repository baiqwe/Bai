# Remote web access to the Hermes dashboard on a headless server (no SSH)

Goal: let the user open the Hermes web dashboard (chat, sessions, profile switcher, config,
`sshd`** so the usual `ssh -L` tunnel is impossible.

## Why you can't just "point a tunnel at the dashboard and be done"

The dashboard binds `127.0.0.1:9119` and gates auth with:

```python
app.state.auth_required = should_require_auth(host, allow_public)
# host == loopback                          -> False (no auth)
# host != loopback AND allow_public(--insecure) -> False (escape hatch)
# host != loopback AND NOT allow_public     -> True  (gate engages, needs a provider)
```

A tunnel process connects to the dashboard **from 127.0.0.1**, so the dashboard always sees a
loopback client → `auth_required` stays **False** → the public tunnel URL gets *full* access with
no password. Hermes' own `dashboard.basic_auth` does not save you here (loopback bypasses the gate).
So: put an **external password gate in front**, don't move the dashboard off loopback.

## Architecture (proven on Debian 13 container, no sshd)

```
browser --HTTPS--> Cloudflare quick tunnel --(localhost)--> Caddy basic_auth :9120 --> Hermes dashboard :9119
```

Caddy handles TLS-to-Cloudflare, HTTP Basic Auth, and reverse-proxies to the untouched dashboard
(Caddy also passes WebSocket upgrades for the chat surface automatically).

## Steps

```bash
mkdir -p /opt/data/bin && cd /opt/data/bin
# 1. binaries
curl -fsSL https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -o cloudflared && chmod +x cloudflared
curl -fsSL "https://caddyserver.com/api/download?…" -o caddy && chmod +x caddy

# 2. password + bcrypt hash
```

Caddyfile (`/opt/data/bin/Caddyfile`) — note the exact address form (see pitfalls):

```
http://:9120 {
	bind 127.0.0.1
	basic_auth {
		admin <BCRYPT_HASH>
	}
	reverse_proxy 127.0.0.1:9119 {
		header_up Host 127.0.0.1:9119
	}
}
```

```bash
# 3. run caddy (detached; give it its own XDG dirs)
  caddy run --config /opt/data/bin/Caddyfile --adapter caddyfile   # background

# 4. quick tunnel (ephemeral public URL, no account)
cloudflared tunnel --url http://127.0.0.1:9120 --no-autoupdate        # background
# URL appears in its log: https://<random-words>.trycloudflare.com
```

## Verify (do all three, local AND public)

```bash
curl -so /dev/null -w '%{http_code}\n'            http://127.0.0.1:9120/   # 401 no auth
curl -so /dev/null -w '%{http_code}\n' -u "$A"    http://127.0.0.1:9120/   # 200 good
curl -so /dev/null -w '%{http_code}\n' -u "$A"    "$U/"                    # 200 via tunnel
curl -so /dev/null -w '%{http_code}\n'            "$U/"                    # 401 via tunnel
curl -s -u "$A" "$U/" | grep -o '<title>[^<]*</title>'                     # Hermes Agent - Dashboard
curl -s -u "$A" "$U/api/status" | head -c 200                              # JSON ok
```

## Pitfalls (these cost real debugging time)

- **Bare `:9120` site address triggers Caddy `auto_https`** → it enables HTTP→HTTPS redirect and
  *every* request 400s (`HTTP/1.0 400 Bad Request`, content-length 0). Fix: force plain HTTP with
  the `http://` scheme — `http://:9120 { ... }`.
- **`127.0.0.1:9120` as the site address matches only `Host: 127.0.0.1:9120`.** The tunnel forwards
  the *trycloudflare* Host header, so nothing matches → Caddy answers **empty `200`, content-length 0**.
  Fix: match any host but still bind loopback — `http://:9120 { bind 127.0.0.1 ... }`.
- **`header_up Host 127.0.0.1:9119` is required.** The dashboard validates the Host header against
  its bound interface; without the rewrite it can reject proxied requests.
- `cloudflared` quick tunnels are **ephemeral** — URL changes on restart, no uptime guarantee,
  and they keep running only until killed / container restarts. Fine for "try it". For a stable
  deployment use a **named tunnel + Cloudflare Access** (domain + real login) instead.
- The Caddy + cloudflared processes started via the process tool are **detached and die on
  container restart**. For persistence, wrap them in an s6/systemd unit or a boot script.
- Password plaintext lives wherever you saved it (e.g. `/opt/data/bin/.dash_pw`, `chmod 600`);

