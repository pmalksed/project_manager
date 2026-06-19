#!/usr/bin/env bash
# Ask the harness to wake the IC (continue its conversation) if it is idle.
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

STATUS="unknown"
if [ -f "$STATE/ic_status.json" ]; then
  STATUS="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("state",""))' "$STATE/ic_status.json" 2>/dev/null || echo unknown)"
fi

if [ "$STATUS" = "running" ]; then
  echo "IC is already running — no wake needed."
  exit 0
fi

touch "$STATE/pm_request_wake"
echo "Wake requested. The harness will resume the IC's conversation shortly."
