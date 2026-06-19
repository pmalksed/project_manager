#!/usr/bin/env bash
# Append a note from the PM to the IC. The IC sees it at the top of its next turn.
# Usage: note_to_ic.sh "your message"   (or pipe the message on stdin)
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

if [ "$#" -gt 0 ]; then
  MSG="$*"
else
  MSG="$(cat)"
fi

if [ -z "${MSG// }" ]; then
  echo "refusing to send an empty note" >&2
  exit 1
fi

{
  echo ""
  echo "----- PM note ($(date '+%Y-%m-%d %H:%M:%S')) -----"
  echo "$MSG"
} >> "$STATE/pm_to_ic.md"

echo "Note delivered to the IC's inbox ($STATE/pm_to_ic.md)."
