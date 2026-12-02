#!/usr/bin/env bash
# System dependencies are installed once in the foreground. The CI job deadline
# bounds this step; never retry a timed-out privileged apt/dpkg process.
set -euo pipefail
export PLAYWRIGHT_DOWNLOAD_CONNECTION_TIMEOUT=60000
echo "Installing Playwright Chromium system dependencies (single foreground attempt)"
if ! python -m playwright install-deps chromium; then
  echo "System dependency installation failed; acceptance remains blocked." >&2
  exit 1
fi
# Only browser downloads are retried. This command does not invoke apt or sudo.
for attempt in 1 2; do
  echo "Installing pinned Playwright Chromium (download attempt $attempt/2)"
  if timeout --kill-after=15s 240s python -m playwright install chromium; then
    exit 0
  fi
  if [ "$attempt" = 1 ]; then sleep 12; fi
done
echo "Chromium download failed; acceptance remains blocked." >&2
exit 1
