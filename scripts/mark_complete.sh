#!/usr/bin/env bash
# THE COMPLETION SWITCH. Flip this only when the project genuinely and verifiably
# satisfies its full specification and is well-tested. It stops the whole system.
# Usage: mark_complete.sh "reason you are satisfied"
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

REASON="${*:-Project marked complete by the PM.}"
{
  echo "completed_at: $(date '+%Y-%m-%d %H:%M:%S')"
  echo "reason: $REASON"
} > "$STATE/project_complete"

echo "Completion switch flipped. The orchestrator will shut everything down."
echo "Reason: $REASON"
