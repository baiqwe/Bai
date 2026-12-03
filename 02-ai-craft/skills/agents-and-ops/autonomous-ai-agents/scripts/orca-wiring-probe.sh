#!/usr/bin/env bash
# Is this headless Orca host actually wired to Codex and Antigravity?
# Read-only: no logins, no launches, no quota-burning agent turns.
#
# Usage: orca-wiring-probe.sh [path-to-orca-ide]
set -uo pipefail

if [ -z "$ORCA_BIN" ]; then
fi
if [ -z "$ORCA_BIN" ] || [ ! -x "$ORCA_BIN" ]; then
  for c in /opt/data/orca-server/*/bin/orca-ide "$HOME"/orca-server/*/bin/orca-ide; do
    [ -x "$c" ] && ORCA_BIN="$c" && break
  done
fi
[ -x "${ORCA_BIN:-}" ] || { echo "orca-ide not found; pass its path as \$1"; exit 2; }

# Background/PTY shells start with a minimal PATH — the Orca CLI spawns `codex`/`agy` by name.
export PATH="$HOME/.npm-global/bin:$HOME/.local/bin:$PATH"

echo "== status =="
"$ORCA_BIN" status 2>&1 | head -12

echo
echo "== agent installed =="
"$ORCA_BIN" agent installed 2>&1 | head -10

echo
echo "== accounts / identity / live quota =="
"$ORCA_BIN" account list --json 2>/dev/null | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)["result"]
except Exception as exc:
    print("  (account list failed:", exc, ")")
    raise SystemExit(0)

cx = d.get("codex", {})
print("codex.systemDefault:", json.dumps(cx.get("systemDefault"), ensure_ascii=False))
print("codex.managed:", [(a.get("id"), a.get("email")) for a in cx.get("accounts", [])])
rl = (d.get("rateLimits") or {}).get("codex") or {}
if rl.get("session") or rl.get("weekly"):
    print("codex.session:", rl.get("session"))
    print("codex.weekly :", rl.get("weekly"))
else:
    print("codex.rateLimits: none — token did not authenticate (or no plan)")

ag = d.get("antigravity") or {}
print("antigravity.accounts:", len(ag.get("accounts") or []))
print("antigravity.currentAccount:", json.dumps(ag.get("currentAccount"), ensure_ascii=False))
print("antigravity.chatUsesAgy:", ag.get("chatUsesAgy"),
      "| signedOut:", ag.get("chatAgySignedOut"),
      "| agyVersion:", ag.get("chatAgyVersion"))
' 2>&1

echo
echo "== worktrees / agents (launch surface) =="
"$ORCA_BIN" worktree ps --json 2>/dev/null | python3 -c '
import json,sys
try: d=json.load(sys.stdin)["result"]
except Exception: print("  (worktree ps failed)"); raise SystemExit(0)
print("  worktrees:", d.get("totalCount"), "| hostScope:", json.dumps(d.get("hostScope"), ensure_ascii=False)[:160])
' 2>&1

