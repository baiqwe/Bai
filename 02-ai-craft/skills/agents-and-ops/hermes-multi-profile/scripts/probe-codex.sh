#!/usr/bin/env bash
# Probe the Codex responses backend directly with a profile's OAuth token.
#
# Purpose: `hermes -z` swallows provider errors into
#   "no final response was produced; treating the run as failed."
# This prints the real HTTP status + body, which is how you discover
# model_not_in_accessible_catalog / invalid_api_key / quota errors.
#
# Usage:
#   ./probe-codex.sh [profile] [model] [prompt]
#
#   profile  default: default
#   model    default: gpt-6.2-sol   (run  python3 list-codex-models.py <profile>  first!)
#   prompt   default: "reply with the single word OK"
#
# Exit codes: 0 request succeeded (HTTP 2xx), 2 no credential, 1 other.
set -uo pipefail


[ -x "$PY" ] || PY="$(command -v python3)"

exec "$PY" - "$PROFILE" "$MODEL" "$PROMPT" <<'PYCODE'
import json, sys, urllib.error, urllib.request
from pathlib import Path

profile, model, prompt = sys.argv[1], sys.argv[2], sys.argv[3]

home = Path.home()
cands = (
    [home / ".hermes" / "auth.json", Path("/opt/data/auth.json")]
    if profile in ("", "default")
    else [
        home / ".hermes" / "profiles" / profile / "auth.json",
        Path("/opt/data/profiles") / profile / "auth.json",
    ]
)
auth = next((c for c in cands if c.exists()), None)
if auth is None:
    print("auth.json not found for profile %r" % profile, file=sys.stderr)
    sys.exit(2)

creds = (json.loads(auth.read_text()).get("credential_pool") or {}).get("openai-codex") or []
if not creds:
          % (auth, profile), file=sys.stderr)
    sys.exit(2)

body = {
    "model": model,
    "instructions": "You are a helpful assistant.",
    "input": [{"type": "message", "role": "user",
               "content": [{"type": "input_text", "text": prompt}]}],
    "stream": True,
    "store": False,
}
req = urllib.request.Request(
    "https://chatgpt.com/backend-api/codex/responses",
    data=json.dumps(body).encode(),
    headers={
        "Content-Type": "application/json",
        "OpenAI-Beta": "responses=experimental",
        "originator": "codex_cli_rs",
    },
)
try:
    resp = urllib.request.urlopen(req, timeout=120)
    raw = resp.read().decode("utf-8", "replace")
    print("HTTP", resp.status, "bytes", len(raw))
    print(raw[:800])
except urllib.error.HTTPError as exc:
    text = exc.read().decode("utf-8", "replace")
    print("HTTP", exc.code)
    print(text[:800])
    if "model_not_in_accessible_catalog" in text or "not supported when using Codex" in text:
        print("\nhint: the model slug is wrong for THIS account. "
              "Run: python3 list-codex-models.py %s" % profile, file=sys.stderr)
    sys.exit(1)
except Exception as exc:
    print("request failed:", type(exc).__name__, exc, file=sys.stderr)
    sys.exit(1)
PYCODE

