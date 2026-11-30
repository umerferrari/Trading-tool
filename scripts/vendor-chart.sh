#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
npm pack lightweight-charts@5.0.9 --ignore-scripts --pack-destination "$tmp" >/dev/null
tar -xzf "$tmp/lightweight-charts-5.0.9.tgz" -C "$tmp"
mkdir -p docs/vendor
cp "$tmp/package/dist/lightweight-charts.standalone.production.mjs" docs/vendor/lightweight-charts.mjs
cp "$tmp/package/LICENSE" docs/vendor/lightweight-charts-LICENSE.txt
cp "$tmp/package/NOTICE" docs/vendor/lightweight-charts-NOTICE.txt
test -s docs/vendor/lightweight-charts.mjs
