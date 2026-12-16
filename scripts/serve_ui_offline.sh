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
bash "$ROOT_DIR/bootstrap.sh" storage-check || fail 'Storage compatibility check failed; see docs/onboarding/TROUBLESHOOTING.md.'

# A former mount may now belong to another drive. Never run its Python,
# even when the old absolute interpreter link still resolves.
VENV="$ROOT_DIR/projects/offline-lab/.venv"
if [[ -f "$VENV/pyvenv.cfg" ]]; then
  [[ ! -L "$VENV/pyvenv.cfg" && "$(cd "$VENV/bin" && pwd -P)" == "$VENV/bin" ]] ||
    fail 'Unsafe Python environment path.'
  home_bin="$(sed -n 's/^home = //p' "$VENV/pyvenv.cfg")"
  [[ "$home_bin" != *$'\n'* ]] || fail 'Ambiguous Python home.'
  if [[ "$home_bin" =~ ^/.*/python/(cpython-3[.]12[.][0-9]+-[a-zA-Z0-9_.-]+)/bin$ ]]; then
    runtime="${BASH_REMATCH[1]}"
    current_bin="$ROOT_DIR/python/$runtime/bin"
    if [[ "$home_bin" != "$current_bin" ]]; then
      staged="$current_bin/python3.12"
      [[ "$(cd "$current_bin" && pwd -P)" == "$current_bin" && -f "$staged" && ! -L "$staged" && -x "$staged" ]] ||
        fail 'Matching staged Python is missing or unsafe. See docs/OFFLINE_REBUILD.md.'
      "$staged" -I -S -B "$ROOT_DIR/scripts/relocate_venv.py" "$ROOT_DIR" "$home_bin" "$runtime" ||
        fail 'Could not relocate Python. See docs/OFFLINE_REBUILD.md.'
    fi
  fi
fi
[[ -x "$PYTHON" ]] ||
  fail 'SSD Python environment is missing or not executable. Complete offline runtime provisioning first.'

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
