#!/bin/sh
# Wrapper render HyperFrames Pemantik: engine terpin lokal (.opencode) + Chrome yang ada.
# HyperFrames tidak menyediakan Chrome terpin utk Linux ARM64, jadi pakai headless shell
# Playwright yang sudah ada; 2 library kurangnya diekstrak lokal di .opencode/chromelibs.
export HYPERFRAMES_BROWSER_PATH=/home/ubuntu/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux-arm64/chrome-headless-shell
export LD_LIBRARY_PATH=/home/ubuntu/OLYPHANTS/.opencode/chromelibs/usr/lib/aarch64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
exec /home/ubuntu/OLYPHANTS/.opencode/node_modules/.bin/hyperframes "$@"
