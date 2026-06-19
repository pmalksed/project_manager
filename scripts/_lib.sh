#!/usr/bin/env bash
# Shared environment for PM control scripts.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT/config.env"

PROJECT_NAME="$(basename "$PROJECT_DIR")"
RUN_DIR="$ROOT/runs/$PROJECT_NAME"
STATE="$RUN_DIR/state"
LOGS="$RUN_DIR/logs"
APP_URL="${APP_URL:-http://localhost:5173}"
SERVE_CONTRACT="$PROJECT_DIR/.pm_harness/serve.json"

mkdir -p "$STATE" "$LOGS"
