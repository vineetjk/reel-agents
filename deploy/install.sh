#!/bin/bash
# Run on the Raspberry Pi (64-bit Raspberry Pi OS) from the project folder: bash deploy/install.sh
set -e
cd "$(dirname "$0")/.."
[ "$(getconf LONG_BIT)" = 64 ] || { echo "Please use 64-bit Raspberry Pi OS."; exit 1; }
sudo apt-get update && sudo apt-get install -y python3-venv ffmpeg git curl
python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
export PATH="$HOME/.local/bin:$PATH"
command -v claude >/dev/null || curl -fsSL https://claude.ai/install.sh | bash
sudo tee /etc/systemd/system/reel-agents.service >/dev/null <<U
[Unit]
Description=Reel agents
After=network-online.target
Wants=network-online.target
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
echo; echo "Installed. Now follow the README from step 3."
