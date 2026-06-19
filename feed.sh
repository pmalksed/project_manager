#!/usr/bin/env bash
# Live feed of what the IC and PM are doing/thinking.
#   ./feed.sh            -> everything (thoughts 💬, reasoning 🧠, actions 🔧, results)
#   ./feed.sh --thoughts -> only the high-level narration + reasoning (no action spam)
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$ROOT/config.env"
PROJECT_NAME="$(basename "$PROJECT_DIR")"
FEED="$ROOT/runs/$PROJECT_NAME/logs/feed.log"
mkdir -p "$(dirname "$FEED")"
touch "$FEED"

case "${1:-}" in
  -t|--thoughts)
    echo "==> live THOUGHTS feed (IC + PM high-level narration + reasoning). Ctrl-C to exit."
    tail -n 200 -f "$FEED" | grep --line-buffered -E '💬|🧠'
    ;;
  *)
    echo "==> live combined feed: $FEED   (Ctrl-C to exit)"
    tail -n 200 -f "$FEED"
    ;;
esac
