#!/usr/bin/env bash
# Sekhem Forge bootstrap: restores the whole toolchain from the repo on Termux (Android), Linux, macOS, or Windows WSL.
# Free tools only. Usage:  bash bootstrap.sh [target_dir]      env: REPO_URL, BRANCH
set -euo pipefail
REPO_URL="${REPO_URL:-https://github.com/z8180/sekhem-forge.git}"
BRANCH="${BRANCH:-main}"
TARGET="${1:-$HOME/sekhem-forge}"

os="linux"
if [ -n "${PREFIX:-}" ] && [ -d "${PREFIX}/bin" ] && echo "$PREFIX" | grep -q termux; then os="termux"
elif [ "$(uname -s)" = "Darwin" ]; then os="macos"
elif grep -qi microsoft /proc/version 2>/dev/null; then os="wsl"; fi
echo "[bootstrap] detected: $os"

need() { command -v "$1" >/dev/null 2>&1; }
install() {
  case "$os" in
    termux) pkg install -y "$@" ;;
    macos) need brew || { echo "Install Homebrew first: https://brew.sh"; exit 1; }; brew install "$@" ;;
    *) if need apt-get; then sudo apt-get update -qq && sudo apt-get install -y -qq "$@";
       elif need dnf; then sudo dnf install -y "$@"; elif need pacman; then sudo pacman -S --noconfirm "$@";
       else echo "Install manually: $*"; exit 1; fi ;;
  esac
}
need git || install git
need python3 || { [ "$os" = termux ] && install python || install python3; }
need curl || install curl
# ffmpeg is only needed for the video quality gate; the security toolchain runs without it.
need ffmpeg || install ffmpeg || echo "[bootstrap] ffmpeg not installed: video gate will be skipped"

if [ -d "$TARGET/.git" ]; then git -C "$TARGET" fetch -q origin "$BRANCH" && git -C "$TARGET" checkout -q "$BRANCH" && git -C "$TARGET" merge -q --ff-only "origin/$BRANCH"
else git clone -q --branch "$BRANCH" "$REPO_URL" "$TARGET"; fi

mkdir -p "$HOME/.sekhem"
[ -f "$HOME/.sekhem/config.env" ] || cp "$TARGET/portable/config.example.env" "$HOME/.sekhem/config.env"
chmod 700 "$HOME/.sekhem"; chmod 600 "$HOME/.sekhem/config.env"
echo "[bootstrap] toolchain restored into $TARGET ; config template in ~/.sekhem/config.env (no secrets inside)"
echo "[bootstrap] next: restore private data:  python3 $TARGET/portable/vault.py import --file backup.sfv --dest ~/.sekhem/private"
echo "[bootstrap] then verify:                 bash $TARGET/portable/verify.sh"
