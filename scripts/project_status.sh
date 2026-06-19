#!/usr/bin/env bash
# Show the IC's checklist and recent git history of the project.
source "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

echo "=== checklist ($PROJECT_DIR/$CHECKLIST_FILE) ==="
if [ -f "$PROJECT_DIR/$CHECKLIST_FILE" ]; then
  cat "$PROJECT_DIR/$CHECKLIST_FILE"
else
  echo "(no checklist yet)"
fi

echo
echo "=== recent git history ==="
git -C "$PROJECT_DIR" log --oneline -n 25 2>/dev/null || echo "(no git history)"

echo
echo "=== working tree status ==="
git -C "$PROJECT_DIR" status --short 2>/dev/null || true
