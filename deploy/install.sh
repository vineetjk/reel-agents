#!/bin/bash
# Install from a git checkout (for working on the code). Most people want the one-line installer instead: see README.
# Run from the project folder as your normal user: bash deploy/install.sh. Safe to run again after git pull.
set -e
cd "$(dirname "$0")/.."
[ "$EUID" != 0 ] || { echo "Run this as your normal user, not with sudo. It asks for your password when it needs it."; exit 1; }
if command -v apt-get >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y python3-venv ffmpeg git curl openssh-client tigervnc-standalone-server openbox xdotool scrot x11-utils fonts-noto-core
  command -v chromium >/dev/null || command -v chromium-browser >/dev/null || sudo apt-get install -y chromium || sudo apt-get install -y chromium-browser || true
elif command -v brew >/dev/null; then
  brew install ffmpeg git
fi
python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
# The setup page is a React app; it needs Node 20.19 or newer to build.
if command -v node >/dev/null && node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit(a>20||(a==20&&b>=19)?0:1)'; then
  npm ci --prefix web --silent && npm run build --prefix web --silent
else
  echo "Node 20.19+ not found, so the setup page isn't built. Install Node, then run: npm ci --prefix web && npm run build --prefix web"
fi
export PATH="$HOME/.local/bin:$PATH"
command -v claude >/dev/null || curl -fsSL https://claude.ai/install.sh | bash
mkdir -p "$HOME/claude-workspace"
.venv/bin/python -m reelagents service install
echo; echo "Installed. Open the setup page:"; .venv/bin/python -m reelagents setup-url
