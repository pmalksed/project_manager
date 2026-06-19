#!/usr/bin/env bash
# Report the app dev-server state and the URL to test.
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

URL="$APP_URL"
if [ -f "$SERVE_CONTRACT" ]; then
  echo "=== serve contract ($SERVE_CONTRACT) ==="
  cat "$SERVE_CONTRACT"
  echo
  CONTRACT_URL="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("url",""))' "$SERVE_CONTRACT" 2>/dev/null || true)"
  if [ -n "${CONTRACT_URL:-}" ]; then URL="$CONTRACT_URL"; fi
else
  echo "(no serve contract yet — the IC has not declared how to run the app)"
fi

echo
echo "TEST_URL=$URL"
echo -n "HTTP status: "
curl -sS -o /dev/null -m 8 -w "%{http_code}\n" "$URL" 2>/dev/null || echo "unreachable"

echo
echo "=== app server log (last 30 lines) ==="
if [ -f "$LOGS/appserver.log" ]; then
  tail -n 30 "$LOGS/appserver.log"
else
  echo "(no app server log yet)"
fi
