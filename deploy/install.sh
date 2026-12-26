#!/bin/bash
# Run on the Raspberry Pi (64-bit Raspberry Pi OS) from the project folder: bash deploy/install.sh
# Safe to run again after an update.
set -e
cd "$(dirname "$0")/.."
[ "$EUID" != 0 ] || { echo "Run this as your normal user, not with sudo. It asks for your password when it needs it."; exit 1; }
[ "$(getconf LONG_BIT)" = 64 ] || { echo "Please use 64-bit Raspberry Pi OS."; exit 1; }
sudo apt-get update
sudo apt-get install -y python3-venv ffmpeg git curl tigervnc-standalone-server openbox xdotool scrot x11-utils fonts-noto-core
command -v chromium >/dev/null || command -v chromium-browser >/dev/null || sudo apt-get install -y chromium || sudo apt-get install -y chromium-browser
python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
export PATH="$HOME/.local/bin:$PATH"
command -v claude >/dev/null || curl -fsSL https://claude.ai/install.sh | bash
mkdir -p "$HOME/claude-workspace"
sudo tee /etc/systemd/system/pi-desktop.service >/dev/null <<U
[Unit]
Description=Virtual desktop for Claude
[Service]
User=$USER
ExecStart=/bin/bash "$PWD/deploy/desktop.sh" :5
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
U
sudo tee /etc/systemd/system/reel-agents.service >/dev/null <<U
[Unit]
Description=Reel agents
After=network-online.target pi-desktop.service
Wants=network-online.target pi-desktop.service
[Service]
User=$USER
WorkingDirectory=$PWD
Environment=PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
Environment=PYTHONUNBUFFERED=1
ExecStart=$PWD/.venv/bin/python -m reelagents run
Restart=always
RestartSec=15
[Install]
WantedBy=multi-user.target
U
sudo systemctl daemon-reload
sudo systemctl enable --now pi-desktop
sudo systemctl try-restart reel-agents
echo; echo "Installed. Now follow the README from step 2."
