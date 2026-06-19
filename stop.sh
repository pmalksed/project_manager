#!/usr/bin/env bash
# Gracefully stop the system: set the stop flag and signal the orchestrator.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$ROOT/config.env"

PROJECT_NAME="$(basename "$PROJECT_DIR")"
STATE="$ROOT/runs/$PROJECT_NAME/state"
mkdir -p "$STATE"

echo "stopped_at: $(date '+%Y-%m-%d %H:%M:%S')" > "$STATE/stop"
echo "==> stop flag written; orchestrator will finish current turns and exit."

if [ -f "$ROOT/orchestrator.pid" ]; then
  PID="$(cat "$ROOT/orchestrator.pid")"
  if kill -0 "$PID" 2>/dev/null; then
    echo "==> signaling orchestrator (pid $PID)"
    kill -TERM "$PID" 2>/dev/null || true
  fi
fi
