#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ] || [ -z "${1:-}" ]; then
  echo "Usage: $0 <target-dir>" >&2
  exit 1
fi

REPO="simon123h/my-tasks"
TARGET_DIR="$1"

TAG=$(curl -fsSL "https://api.github.com/repos/${REPO}/releases/latest" | grep -m1 '"tag_name":' | cut -d'"' -f4)
ZIP_URL="https://github.com/${REPO}/releases/download/${TAG}/my-tasks-${TAG}-slim.zip"

TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

echo "Downloading ${REPO} ${TAG}..."
curl -fL "$ZIP_URL" -o "$TMP_DIR/release.zip"
unzip -q "$TMP_DIR/release.zip" -d "$TMP_DIR/stage"

mkdir -p "$TARGET_DIR"
rm -rf "$TARGET_DIR/backend" "$TARGET_DIR/frontend"
cp -r "$TMP_DIR/stage/my-tasks/"* "$TARGET_DIR/"

echo "Installed ${TAG} to ${TARGET_DIR}"
