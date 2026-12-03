#!/usr/bin/env python3
"""List the Codex models a Hermes profile's ChatGPT-OAuth account can actually use.

Hermes ships a hardcoded DEFAULT_CODEX_MODELS list that frequently does not
match the account (picking from it yields
HTTP 400 "model is not supported when using Codex with a ChatGPT account",
subreason model_not_in_accessible_catalog). Run this first.

Usage:
    python3 list-codex-models.py [profile] [client_version]

    profile         defaults to "default"
    client_version  defaults to $CODEX_CLIENT_VERSION or 0.172.0

Exit codes: 0 ok, 2 no credential, 3 HTTP error.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path



def auth_path(profile: str) -> Path:
    """Locate auth.json for a Hermes profile across the usual layouts."""
    home = Path.home()
    if profile in ("", "default"):
        cands = [
            home / ".hermes" / "auth.json",
            Path("/opt/data/auth.json"),
            Path("/etc/hermes/auth.json"),
        ]
    else:
        cands = [
            home / ".hermes" / "profiles" / profile / "auth.json",
            Path("/opt/data/profiles") / profile / "auth.json",
            Path("/etc/hermes/profiles") / profile / "auth.json",
        ]
    for c in cands:
        if c.exists():
            return c
    raise SystemExit(
        "auth.json not found for profile %r; tried:\n  " % profile
        + "\n  ".join(str(c) for c in cands)
    )


    path = auth_path(profile)
    data = json.loads(path.read_text())
    creds = (data.get("credential_pool") or {}).get("openai-codex") or []
    if not creds:
        print(
            "no openai-codex credential in %s\n"
            "run: hermes -p %s auth add openai-codex --no-browser" % (path, profile),
            file=sys.stderr,
        )
        sys.exit(2)
    return creds[0]["access_token"]


def main() -> None:
    profile = sys.argv[1] if len(sys.argv) > 1 else "default"
    client_version = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_CLIENT_VERSION

    url = (
        "https://chatgpt.com/backend-api/codex/models"
        f"?client_version={client_version}"
    )
    req = urllib.request.Request(
        url,
        headers={
            "OpenAI-Beta": "responses=experimental",
            "originator": "codex_cli_rs",
        },
    )
    try:
        payload = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:400]
        print(f"HTTP {exc.code}: {body}", file=sys.stderr)
        if exc.code == 400 and "client_version" in body:
            print(
                "hint: client_version is a REQUIRED query param — pass it explicitly",
                file=sys.stderr,
            )
        sys.exit(3)
    except Exception as exc:  # network
        print(f"request failed: {exc}", file=sys.stderr)
        sys.exit(3)

    models = payload.get("models") or payload.get("data") or []
    if not models:
        print(json.dumps(payload)[:1500])
        return
    print(f"profile={profile}  client_version={client_version}")
    print(f"{'slug':24s} {'in_api':7s} name")
    print("-" * 60)
    for m in models:
        slug = m.get("slug") or m.get("id") or "?"
        print(f"{slug:24s} {str(m.get('supported_in_api')):7s} {m.get('display_name') or ''}")


if __name__ == "__main__":
    main()

