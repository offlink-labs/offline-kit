#!/bin/bash
# Serve the already built OFFLINE-KIT UI without make, Node, or network access.
set -euo pipefail

fail() {
  printf 'OFFLINE-KIT UI: %s\n' "$1" >&2
  exit 1
}

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
PYTHON="$ROOT_DIR/projects/offline-lab/.venv/bin/python"
PORT="${OFFLINE_KIT_UI_PORT:-8011}"

[[ "$PORT" =~ ^[0-9]{1,5}$ ]] || fail 'Port must contain 1–5 decimal digits.'
PORT_NUMBER=$((10#$PORT))
(( PORT_NUMBER >= 1 && PORT_NUMBER <= 65535 )) || fail 'Port must be between 1 and 65535.'
[[ -f "$ROOT_DIR/src/offline_kit/web.py" ]] || fail 'UI server source is missing from this checkout.'
[[ -d "$ROOT_DIR/frontend/dist" && ! -L "$ROOT_DIR/frontend/dist" &&
   -f "$ROOT_DIR/frontend/dist/index.html" ]] ||
  fail 'Compiled UI is missing. Restore the verified staged UI bundle before launching.'
[[ -x "$PYTHON" ]] ||
  fail 'SSD Python environment is missing or not executable. Complete offline runtime provisioning first.'

bash "$ROOT_DIR/bootstrap.sh" storage-check || fail 'Storage compatibility check failed; see docs/onboarding/TROUBLESHOOTING.md.'

export PYTHONPATH="$ROOT_DIR/src"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONNOUSERSITE=1
cd "$ROOT_DIR"
"$PYTHON" -c 'import fastapi, uvicorn' ||
  fail 'SSD Python environment cannot import FastAPI and Uvicorn on this Mac.'

# Missing Ollama can be installed from the reviewed staged ZIP after confirmation.
# Bootstrap retains server ownership/model-store checks; browsing stays optional.
if (unset OFFLINE_KIT_LOGIN_OUTPUT_FD; bash "$ROOT_DIR/bootstrap.sh" start) 3>&-; then
  printf 'To stop services and eject after finishing: cd ~ && bash "%s/scripts/eject_offline.sh"\n' "$ROOT_DIR"
else
  printf 'OFFLINE-KIT UI: Local chat unavailable. Continuing with Home, Search, Library, Download, and Settings. See docs/OLLAMA_OFFLINE_SETUP.md for offline setup or startup troubleshooting.\n' >&2
fi

printf 'OFFLINE-KIT UI: open http://127.0.0.1:%s/ and press Ctrl-C here to stop.\n' "$PORT_NUMBER"
exec "$PYTHON" -m offline_kit.cli_server --port "$PORT_NUMBER"
