# Source this file in each operator Terminal.
export SSD=/Volumes/OFFLINE-KIT
export REPO="$SSD/offline-kit-main"
export KIT="$SSD/map02-m1-acceptance-2026-11-21-r6"
export PY="$REPO/projects/offline-lab/.venv/bin/python"
export MAP05_PYTHON="$PY"
export NODE="$KIT/tools/node"
export PLAYWRIGHT_MODULE="$KIT/tools/node_modules/playwright/index.mjs"
export CHROME_PATH='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
export PATH="$KIT/tools:$PATH"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export V4="$REPO/maps/imports/places-index/pt-lisbon-addresses/m4-2026-11-11-v4/places.sqlite"
