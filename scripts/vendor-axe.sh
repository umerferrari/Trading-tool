#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
npm pack axe-core@4.10.3 --ignore-scripts --pack-destination "$tmp" >/dev/null
tar -xzf "$tmp/axe-core-4.10.3.tgz" -C "$tmp"
mkdir -p qa-tools
cp "$tmp/package/axe.min.js" qa-tools/axe.min.js
test -s qa-tools/axe.min.js
