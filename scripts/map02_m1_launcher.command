#!/bin/bash
# Copied to the root of the private acceptance bundle by its preparation script.
set -u
BUNDLE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$BUNDLE_DIR" || exit 1
if [[ ! -f bundle-manifest.json ]]; then
  echo 'Open this launcher from the prepared MAP-02 acceptance bundle, not the source checkout.'
  exit 1
fi
MAP02_SELECTED_PYTHON=''
if [[ -d "$BUNDLE_DIR/../checkout" || "$BUNDLE_DIR" == /Volumes/OFFLINE-KIT/M1-maps-r7/MAP-02 ]]; then
  candidates=("${MAP02_PYTHON:-$BUNDLE_DIR/../checkout/projects/offline-lab/.venv/bin/python}")
else
  candidates=("${MAP02_PYTHON:-}"
    /Volumes/OFFLINE-KIT/offline-kit-main/projects/offline-lab/.venv/bin/python
    /Volumes/OFFLINE-KIT/offline-kit/projects/offline-lab/.venv/bin/python
    "$(command -v python3 || true)")
fi
for candidate in "${candidates[@]}"; do
  [[ -n "$candidate" && -x "$candidate" ]] || continue
  if "$candidate" -c 'import sys; assert sys.version_info >= (3,10); import fastapi,uvicorn,httpx' >/dev/null 2>&1; then
    MAP02_SELECTED_PYTHON="$candidate"
    break
  fi
done
if [[ -z "$MAP02_SELECTED_PYTHON" ]]; then
  echo 'No working Python environment with fastapi, uvicorn and httpx was found.'
  echo 'Stay online and finish the Python prerequisites in README.md first.'
  echo 'To select an existing environment, set MAP02_PYTHON to its executable path.'
  exit 1
fi
echo "Bundle: $BUNDLE_DIR"
echo "Python: $MAP02_SELECTED_PYTHON"
mode="${1:-}"
interactive=0
if [[ -z "$mode" ]]; then
  interactive=1
  echo '1) Preflight — run this first, while online'
  echo '2) Automated M1 acceptance — only after manually disconnecting networks'
  echo '3) Start local viewer — for manual offline checks (Ctrl-C stops it)'
  echo '4) Exit'
  read -r -p 'Choose 1–4: ' choice
  case "$choice" in
    1) mode=--preflight ;;
    2) mode=--run ;;
    3) mode=--viewer ;;
    4) exit 0 ;;
    *) echo 'No action selected.'; exit 1 ;;
  esac
fi
case "$mode" in
  --preflight)
    "$MAP02_SELECTED_PYTHON" scripts/run_map02_m1_acceptance.py --preflight
    result=$?
    ;;
  --run)
    echo 'Use the 8 GB M1. Save work, quit Chrome, and keep the SSD connected.'
    echo 'Turn Wi-Fi off; disconnect Ethernet, tethering, hotspots and VPNs.'
    echo 'Remote access will disconnect. Keep networks off until testing finishes.'
    read -r -p 'When physically disconnected and ready, type OFFLINE: ' answer
    if [[ "$answer" != OFFLINE ]]; then echo 'Test not started.'; exit 1; fi
    "$MAP02_SELECTED_PYTHON" scripts/run_map02_m1_acceptance.py --confirm-disconnected
    result=$?
    echo 'Remain offline for the visible/recovery checklist in README.md.'
    echo 'Evidence is under evidence/<timestamp>/. Automated success is not final acceptance.'
    ;;
  --viewer)
    "$MAP02_SELECTED_PYTHON" scripts/run_map02_m1_acceptance.py --preflight
    result=$?
    if [[ "$result" -eq 0 ]]; then
      echo 'Open http://127.0.0.1:8778 in Chrome, then choose Explore maps.'
      echo 'Press Ctrl-C here when finished. This server uses only the test bundle.'
      "$MAP02_SELECTED_PYTHON" scripts/map02_acceptance_server.py
      result=$?
    fi
    ;;
  *) echo 'Usage: launcher [--preflight|--run|--viewer]'; exit 1 ;;
esac
if [[ "$result" -ne 0 ]]; then
  echo "Stopped with exit code $result. Preserve the output; do not mark acceptance passed."
fi
if [[ "$interactive" -eq 1 && -t 0 ]]; then read -r -p 'Press Return to close this launcher.' ignored; fi
exit "$result"
