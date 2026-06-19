#!/usr/bin/env bash
# Launch the orchestrator (IC + PM loop). Runs in the foreground; logs also go to
# runs/<project>/logs/. Use `nohup ./start.sh &` to detach, or just leave it.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [ ! -f "$ROOT/config.env" ]; then
  echo "ERROR: config.env not found. Run ./setup.sh and edit config.env first." >&2
  exit 1
fi

# Make node / claude reachable even from a minimal PATH.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if command -v npm >/dev/null 2>&1; then
  export PATH="$(npm config get prefix 2>/dev/null)/bin:$PATH"
fi

chmod +x "$ROOT"/scripts/*.sh 2>/dev/null || true

if ! command -v claude >/dev/null 2>&1; then
  echo "ERROR: 'claude' not on PATH. Run ./setup.sh." >&2
  exit 1
fi

# shellcheck disable=SC1091
source "$ROOT/config.env"
CAFFEINATE="${CAFFEINATE:-1}"

echo "$$" > "$ROOT/orchestrator.pid"
trap 'rm -f "$ROOT/orchestrator.pid"' EXIT

if [ "$CAFFEINATE" = "1" ] && command -v caffeinate >/dev/null 2>&1; then
  echo "==> running under caffeinate (machine will stay awake)"
  exec caffeinate -dimsu python3 "$ROOT/orchestrator.py"
else
  exec python3 "$ROOT/orchestrator.py"
fi
