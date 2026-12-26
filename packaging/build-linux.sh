#!/usr/bin/env bash
# Builds the Linux app inside python:3.12-slim-bullseye (glibc 2.31, so it runs on Raspberry Pi OS 11+, Ubuntu 20.04+ and Debian 11+).
# Usage (from the repo root, after the setup page is built): bash packaging/build-linux.sh linux-x64|linux-arm64
set -euo pipefail
TARGET="$1"
export DEBIAN_FRONTEND=noninteractive PIP_DISABLE_PIP_VERSION_CHECK=1
# PyInstaller needs objdump. Debian 11's packages may have moved to the archive by now.
if ! apt-get update -qq; then
  sed -i 's|deb.debian.org|archive.debian.org|g; /security/d' /etc/apt/sources.list
  apt-get -o Acquire::Check-Valid-Until=false update -qq
fi
apt-get install -y -qq --no-install-recommends binutils >/dev/null
python -m pip install -q -r requirements.txt -r packaging/requirements-build.txt
pyinstaller --noconfirm --clean --log-level WARN --distpath dist --workpath build packaging/reel-agents.spec
python packaging/smoke.py dist/reel-agents/reel-agents
tar -czf "reel-agents-$TARGET.tar.gz" -C dist reel-agents
ls -lh "reel-agents-$TARGET.tar.gz"
