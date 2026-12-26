#!/usr/bin/env bash
# Installs reel-agents on macOS, Raspberry Pi OS (64-bit), Ubuntu or Debian, starts it on boot and prints the setup page's address.
#
#   curl -fsSL https://github.com/vineetjk/reel-agents/releases/latest/download/install.sh | bash
#
# The repo is private, so GitHub needs to know it's you:
#   GITHUB_TOKEN=github_pat_… bash install.sh          (a fine-grained token with read access to this repo's contents)
#   bash install.sh --file reel-agents-linux-arm64.tar.gz   (a file you downloaded from the Releases page)
#
# Options: --version v0.3.0   --no-desktop (skip Claude's virtual screen on Linux)   --no-claude   --no-service
set -euo pipefail

REPO="vineetjk/reel-agents"
VERSION="latest"; FILE=""; DESKTOP=1; CLAUDE=1; SERVICE=1
while [ $# -gt 0 ]; do
  case "$1" in
    --version) VERSION="$2"; shift 2 ;;
    --file) FILE="$2"; shift 2 ;;
    --no-desktop) DESKTOP=0; shift ;;
    --no-claude) CLAUDE=0; shift ;;
    --no-service) SERVICE=0; shift ;;
    -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\033[31mError: %s\033[0m\n' "$*" >&2; exit 1; }
[ "$(id -u)" != 0 ] || die "Run this as your normal user, not with sudo. It asks for your password when it needs it."

case "$(uname -s)" in
  Darwin) OS=macos ;;
  Linux) OS=linux ;;
  *) die "This installer supports macOS and Linux." ;;
esac
case "$(uname -m)" in
  arm64|aarch64) ARCH=arm64 ;;
  x86_64|amd64) ARCH=x64 ;;
  *) die "Unsupported processor $(uname -m). On a Raspberry Pi, use the 64-bit Raspberry Pi OS." ;;
esac
ASSET="reel-agents-$OS-$ARCH.tar.gz"
HOME_DIR="${REEL_HOME:-$HOME/.reel-agents}"
BIN_DIR="$HOME/.local/bin"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

# ---- 1. the programs it uses ----
say "Installing ffmpeg, git and ssh"
if [ "$OS" = linux ]; then
  command -v apt-get >/dev/null || die "No apt-get here. Install ffmpeg, git and openssh-client yourself, then run this with --no-desktop."
  PKGS="ffmpeg git openssh-client curl ca-certificates"
  [ "$DESKTOP" = 1 ] && PKGS="$PKGS tigervnc-standalone-server openbox xdotool scrot x11-utils fonts-noto-core"
  sudo apt-get update -qq
  # shellcheck disable=SC2086
  sudo apt-get install -y -qq $PKGS
  if [ "$DESKTOP" = 1 ] && ! command -v chromium >/dev/null && ! command -v chromium-browser >/dev/null; then
    sudo apt-get install -y -qq chromium || sudo apt-get install -y -qq chromium-browser || echo "No Chromium package found; Claude's screen will have no browser."
  fi
else
  if command -v brew >/dev/null; then
    for p in ffmpeg git; do command -v "$p" >/dev/null || brew install "$p"; done
  else
    command -v ffmpeg >/dev/null || echo "ffmpeg is missing. Install Homebrew (https://brew.sh), then: brew install ffmpeg"
  fi
fi

# ---- 2. reel-agents itself ----
if [ -z "$FILE" ]; then
  say "Downloading $ASSET ($VERSION)"
  if [ -n "${GITHUB_TOKEN:-}" ]; then
    API="https://api.github.com/repos/$REPO/releases/$([ "$VERSION" = latest ] && echo latest || echo "tags/$VERSION")"
    AUTH=(-H "Authorization: Bearer $GITHUB_TOKEN" -H "X-GitHub-Api-Version: 2022-11-28")
    curl -fsSL "${AUTH[@]}" -o "$TMP/release.json" "$API" || die "GitHub refused the token or there is no such release."
    if command -v python3 >/dev/null; then
      ID="$(python3 -c 'import json,sys; print(next((a["id"] for a in json.load(open(sys.argv[1]))["assets"] if a["name"] == sys.argv[2]), ""))' "$TMP/release.json" "$ASSET")"
    else
      ID="$(tr ',' '\n' < "$TMP/release.json" | grep -B3 "\"name\": *\"$ASSET\"" | sed -n 's/.*"url": *"[^"]*\/assets\/\([0-9]*\)".*/\1/p' | head -1)"
    fi
    [ -n "$ID" ] || die "No $ASSET in that release."
    curl -fSL "${AUTH[@]}" -H "Accept: application/octet-stream" -o "$TMP/$ASSET" "https://api.github.com/repos/$REPO/releases/assets/$ID"
  else
    URL="https://github.com/$REPO/releases/$([ "$VERSION" = latest ] && echo latest/download || echo "download/$VERSION")/$ASSET"
    curl -fSL -o "$TMP/$ASSET" "$URL" || die "Couldn't download $ASSET. While the repo is private, set GITHUB_TOKEN or pass --file with a file from the Releases page."
  fi
  FILE="$TMP/$ASSET"
fi
[ -f "$FILE" ] || die "No such file: $FILE"
say "Installing to $HOME_DIR"
mkdir -p "$HOME_DIR" "$BIN_DIR"
rm -rf "$HOME_DIR/app.new"; mkdir "$HOME_DIR/app.new"
tar -xzf "$FILE" -C "$HOME_DIR/app.new" --strip-components=1
[ -x "$HOME_DIR/app.new/reel-agents" ] || die "That file doesn't hold reel-agents."
[ "$OS" = macos ] && xattr -dr com.apple.quarantine "$HOME_DIR/app.new" 2>/dev/null || true
"$HOME_DIR/app.new/reel-agents" version >/dev/null || die "The program doesn't run on this machine (on Linux it needs glibc 2.31 or newer, e.g. Raspberry Pi OS Bookworm or Ubuntu 22.04)."
rm -rf "$HOME_DIR/app.old"; [ -d "$HOME_DIR/app" ] && mv "$HOME_DIR/app" "$HOME_DIR/app.old"
mv "$HOME_DIR/app.new" "$HOME_DIR/app"; rm -rf "$HOME_DIR/app.old"
ln -sf "$HOME_DIR/app/reel-agents" "$BIN_DIR/reel-agents"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) echo "Add $BIN_DIR to your PATH to type reel-agents anywhere." ;; esac

# ---- 3. Claude Code ----
if [ "$CLAUDE" = 1 ] && ! command -v claude >/dev/null && [ ! -x "$BIN_DIR/claude" ]; then
  say "Installing Claude Code"
  curl -fsSL https://claude.ai/install.sh | bash || echo "Claude Code didn't install. Try again later: curl -fsSL https://claude.ai/install.sh | bash"
fi

# ---- 4. start on boot ----
if [ "$SERVICE" = 1 ]; then
  say "Starting reel-agents and setting it to start on boot"
  "$HOME_DIR/app/reel-agents" service install
  sleep 2
fi

echo
say "Done. Open the setup page in a browser on this machine or any device on the same Wi-Fi:"
echo
echo "    $("$HOME_DIR/app/reel-agents" setup-url)"
echo
echo "The address holds a one-time setup code for your first visit. Run 'reel-agents setup-url' to see it again."
