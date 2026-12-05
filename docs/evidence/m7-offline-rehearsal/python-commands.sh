#!/bin/bash
set -euo pipefail
TASK_DIR="$(cd "$(dirname "$0")" && pwd -P)"
PYTHON_RUNTIME="$TASK_DIR/runtime/cpython-3.12.16-macos26-arm64/bin/python3.12"
UV_TOOL="$TASK_DIR/tools/uv-aarch64-apple-darwin/uv"
offline() {
  /usr/bin/env -i PATH=/usr/bin:/bin TMPDIR="$TASK_DIR/tmp" \
    UV_CACHE_DIR="$TASK_DIR/cache" UV_PYTHON_INSTALL_DIR="$TASK_DIR/python-install" \
    UV_PYTHON_DOWNLOADS=never UV_OFFLINE=1 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
    /usr/bin/sandbox-exec -f "$TASK_DIR/deny-network.sb" "$@"
}
cd "$TASK_DIR/project"
offline "$PYTHON_RUNTIME" "$TASK_DIR/network_probe.py"
offline "$UV_TOOL" --version
offline "$UV_TOOL" --no-config --quiet export --offline --frozen --no-emit-project \
  --format requirements-txt --output-file "$TASK_DIR/requirements.lock.txt"
offline "$UV_TOOL" --no-config venv --python "$PYTHON_RUNTIME" .venv
offline "$UV_TOOL" --no-config pip sync --offline --no-index --require-hashes \
  --find-links "$TASK_DIR/wheelhouse" --python "$TASK_DIR/project/.venv/bin/python" \
  "$TASK_DIR/requirements.lock.txt"
offline "$UV_TOOL" --no-config sync --offline --frozen --no-index \
  --find-links "$TASK_DIR/wheelhouse" --python "$PYTHON_RUNTIME"
offline "$TASK_DIR/project/.venv/bin/python" "$TASK_DIR/smoke.py"
