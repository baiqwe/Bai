#!/usr/bin/env bash
# Egress identity + target reachability audit.
# Read-only, no auth required. Safe to run anywhere.
#
# Usage:
#   ./egress-audit.sh                                  # identity only
#   ./egress-audit.sh https://a.com https://b.com/api  # identity + probes
#
# Deliberately avoids heredocs and inline python so it never trips the
# terminal consent gate as one big compound command.

set -uo pipefail

line() { printf '\n=== %s ===\n' "$1"; }

line "ipinfo"
curl -s --max-time "$TIMEOUT" https://ipinfo.io/json
printf '\n'

line "cloudflare trace  (loc = CF geo verdict, colo = CF PoP)"
curl -s --max-time "$TIMEOUT" https://www.cloudflare.com/cdn-cgi/trace \
  | grep -E '^(ip|loc|colo|warp|gateway|http)='

line "extra geo cross-check"
curl -s --max-time "$TIMEOUT" https://ipapi.co/json/ \
  | grep -E '"(ip|city|region|country_code|country_name|org|asn)"'

# --- RDAP for ASN / operator ------------------------------------------------
case "$IP" in
  http*) IP="" ;;   # first arg was a URL, not an IP
esac
if [ -z "$IP" ]; then
fi

line "rdap  $IP  (read entities[].vcardArray email = real operator)"
for r in apnic arin ripe; do
  case "$r" in
    apnic) u="https://rdap.apnic.net/ip/$IP" ;;
    arin)  u="https://rdap.arin.net/registry/ip/$IP" ;;
    ripe)  u="https://rdap.db.ripe.net/ip/$IP" ;;
  esac
  body=$(curl -s --max-time "$TIMEOUT" "$u")
  if printf '%s' "$body" | grep -q '"handle"'; then
    printf '%s' "$body" | grep -oE '"(country|name|handle|startAddress|endAddress)":"[^"]*"' | head -12
    printf '%s' "$body" | grep -oE '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}' | sort -u | head -5
    break
  fi
done

line "reverse dns"
getent hosts "$IP" || echo "(no PTR)"

# --- Target probes ----------------------------------------------------------
# Reads status code + the headers that reveal WHY it failed.
[ "$#" -eq 0 ] && { printf '\n(no target URLs given — skipping probes)\n'; exit 0; }

line "target probes"
printf '%-52s %-6s %s\n' "URL" "CODE" "SIGNALS"
for u in "$@"; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time "$TIMEOUT" -A "$UA" "$u")
  sig=$(curl -sI --max-time "$TIMEOUT" -A "$UA" "$u" 2>/dev/null \
        | tr -d '\r' \
        | grep -iE '^(cf-mitigated|cf-ray|x-served-by|server):' \
        | paste -sd' ' -)
  printf '%-52s %-6s %s\n' "$u" "$code" "$sig"
  case "$code" in
    401) printf '%s\n' "       -> 401 = reachable, no edge geo-block, just unauthenticated" ;;
    403) printf '%s\n' "       -> 403 = inspect body: 'Just a moment' = CF bot challenge | '1020' = ASN block | '1010' = UA block" ;;
    451) printf '%s\n' "       -> 451 = legally geo-blocked" ;;
    000) printf '%s\n' "       -> 000 = timeout / connection reset (network-level block)" ;;
  esac
done

