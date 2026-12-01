#!/usr/bin/env bash
# Bounded retry for transient Chromium/apt mirror failures. No dependency bypass.
set -euo pipefail
export PLAYWRIGHT_DOWNLOAD_CONNECTION_TIMEOUT=60000
for attempt in 1 2; do
  echo "Installing pinned Playwright Chromium and system dependencies (attempt $attempt/2)"
  if timeout --kill-after=15s 240s python -m playwright install --with-deps chromium; then
    exit 0
  fi
  if [ "$attempt" = 1 ]; then sleep 12; fi
done
echo "Chromium and dependency installation failed; acceptance remains blocked." >&2
exit 1
