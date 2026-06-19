#!/usr/bin/env bash
# One-time setup: install Node.js, the Claude Code CLI, and a browser for the PM.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

echo "==> project_manager setup"

# --- Homebrew -------------------------------------------------------------- #
if ! command -v brew >/dev/null 2>&1; then
  echo "ERROR: Homebrew not found. Install it from https://brew.sh first." >&2
  exit 1
fi
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

# --- Node.js --------------------------------------------------------------- #
if ! command -v node >/dev/null 2>&1; then
  echo "==> installing Node.js via Homebrew"
  brew install node
else
  echo "==> Node.js present: $(node --version)"
fi

NPM_BIN="$(npm config get prefix 2>/dev/null)/bin"
export PATH="$NPM_BIN:$PATH"

# --- Claude Code CLI ------------------------------------------------------- #
if ! command -v claude >/dev/null 2>&1; then
  echo "==> installing Claude Code CLI (@anthropic-ai/claude-code)"
  npm install -g @anthropic-ai/claude-code
else
  echo "==> claude present: $(claude --version 2>&1 | head -1)"
fi

# --- Browser for the PM (Playwright) -------------------------------------- #
echo "==> installing a Chromium for the PM's browser testing (Playwright)"
npx -y playwright install chromium || echo "WARN: playwright chromium install failed; PM browser testing may not work."

# --- config.env ------------------------------------------------------------ #
if [ ! -f "$ROOT/config.env" ]; then
  cp "$ROOT/config.env.example" "$ROOT/config.env"
  echo "==> created config.env from template. EDIT IT and set ANTHROPIC_API_KEY + PROJECT_DIR."
else
  echo "==> config.env already exists (left untouched)."
fi

# --- make scripts executable ---------------------------------------------- #
chmod +x "$ROOT"/scripts/*.sh "$ROOT"/*.sh 2>/dev/null || true

echo
echo "==> setup complete."
echo "    claude: $(command -v claude || echo NOT-FOUND)"
echo "    node:   $(command -v node || echo NOT-FOUND)"
echo
echo "Next:"
echo "  1) Read the SECURITY section of README.md and harden this machine."
echo "  2) Edit config.env (set ANTHROPIC_API_KEY and PROJECT_DIR)."
echo "  3) Run ./start.sh"
