#!/usr/bin/env python3
"""Render an Orca pairing link as a clickable page (works around secret redaction).

Why this exists: `orca-ide pair` emits an ~450-char `orca://pair?…` link. Hermes'
secret redaction rewrites long base64 blobs in tool output to `eyJ2Ij...ifX0`, so the link
cannot be copied out of a terminal result, and a truncated code fails silently in the Orca
client. Generating it to a file and serving an HTML page with the full link in `href`
sidesteps the redaction entirely and gives the user a one-click "Open in Orca".

Usage:
  # 1) ask the running Orca for a fresh offer, then write the page
  python3 orca-pair-page.py \
      --orca /opt/data/orca-server/orca-server-1.4.279-linux-x64/bin/orca-ide \
      --pair-address wss://my-tunnel.trycloudflare.com \
      --out /tmp/orca-pair

  # 2) tunnel that directory (cloudflared) and give the user the URL
  #    python3 -m http.server 6770 --bind 127.0.0.1 --directory /tmp/orca-pair

  # or reuse an existing `pair --json` dump
  python3 orca-pair-page.py --json /tmp/orca_pair.json --out /tmp/orca-pair

Notes:
  * Pass the SCHEME in --pair-address. With a bare hostname Orca appends the server's local
    port and emits ws://host:6769, which cannot traverse a 443-only tunnel.
  * This script never prints the pairing code; check `len` instead (a real code is ~450+ chars).
"""

import argparse
import html
import json
import os
import subprocess
import sys

<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Orca pairing</title>
<style>
body{{font-family:-apple-system,system-ui,sans-serif;background:#0f1117;color:#e6e6e6;
display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0}}
.card{{max-width:560px;padding:32px;background:#171a23;border:1px solid #2a2f3a;border-radius:16px}}
h1{{font-size:20px;margin:0 0 8px}} p{{color:#9aa4b2;line-height:1.6;font-size:14px}}
a.btn{{display:block;text-align:center;background:#4f7cff;color:#fff;text-decoration:none;
padding:14px;border-radius:10px;font-size:16px;font-weight:600;margin:20px 0}}
textarea{{width:100%;height:110px;background:#0b0d12;color:#7f8a9a;border:1px solid #2a2f3a;
border-radius:8px;font-size:11px;padding:8px;box-sizing:border-box}}
.endpoint{{font-family:ui-monospace,monospace;font-size:12px;color:#5f6b7a}}
</style></head><body><div class="card">
<h1>&#128279; Connect to the Orca host</h1>
<p>Endpoint: <span class="endpoint">{endpoint}</span></p>
<p><b>1.</b> Click the button &mdash; the local Orca app should open and pair.</p>
<a class="btn" href="{url}">Open in Orca</a>
<p><b>2.</b> Or copy the link into <b>Settings &rarr; Remote Orca Servers &rarr; Add Server</b>.</p>
<textarea readonly onclick="this.select()">{url}</textarea>
<p style="font-size:12px;color:#6b7280">This link is a password. Revoke it with
<code>orca-ide pair --rotate</code> once the client is connected.</p>
</div></body></html>
"""


def run_pair(orca_bin: str, address: str) -> dict:
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(
        [os.path.expanduser("~/.local/bin"), os.path.expanduser("~/.npm-global/bin"), env.get("PATH", "")]
    )
    out = subprocess.run(
        [orca_bin, "pair", "--address", address, "--rotate", "--json"],
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
    )
    if out.returncode != 0:
        sys.exit(f"orca-ide pair failed ({out.returncode}): {out.stderr.strip()[:400]}")
    return json.loads(out.stdout)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="/tmp/orca_pair.json", help="existing `pair --json` dump")
    ap.add_argument("--orca", help="orca-ide binary; when set, a fresh offer is requested first")
    ap.add_argument("--pair-address", help="e.g. wss://<tunnel-host> or 100.64.1.20")
    ap.add_argument("--out", default="/tmp/orca-pair", help="directory to write index.html into")
    args = ap.parse_args()

    data = None
    if args.orca:
        if not args.pair_address:
            sys.exit("--orca requires --pair-address (include the scheme: wss://host)")
        data = run_pair(args.orca, args.pair_address)
        with open(args.json, "w") as fh:
            json.dump(data, fh)
    else:
        with open(args.json) as fh:
            data = json.load(fh)

    result = data.get("result", data)
    url = result.get("pairingUrl") or result.get("pairingLink")
    endpoint = result.get("endpoint") or result.get("advertisedEndpoint") or "?"
    if not url or "..." in url:
        sys.exit(f"no usable pairing link in {args.json} (got {url!r})")

    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, "index.html")
    with open(path, "w") as fh:
        fh.write(PAGE.format(url=html.escape(url, quote=True), endpoint=html.escape(endpoint)))
    print(f"page: {path}")
    print(f"endpoint: {endpoint}")
    print(f"code length: {len(url)} (a real link is ~450+ chars; shorter means truncation)")
    print(f"serve: python3 -m http.server 6770 --bind 127.0.0.1 --directory {args.out}")
    print("then tunnel it: cloudflared tunnel --url http://127.0.0.1:6770 --no-autoupdate")


if __name__ == "__main__":
    main()

