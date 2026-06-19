#!/usr/bin/env bash
# Report whether the IC is running and what it's been doing.
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

echo "=== IC status ==="
if [ -f "$STATE/ic_status.json" ]; then
  cat "$STATE/ic_status.json"
else
  echo "(no status yet)"
fi
echo
echo "=== recent IC activity (last 50 lines) ==="
if [ -f "$LOGS/ic.log" ]; then
  tail -n 50 "$LOGS/ic.log"
else
  echo "(no IC log yet)"
fi
