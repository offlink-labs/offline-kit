#!/bin/bash
# Use an existing offline environment; never install or download anything.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
if [[ "${1:-}" != --confirm-offline ]]; then
  echo 'Disconnect networking, close other Safari tabs, stop existing toolkit services, then run:'
  printf '  bash %q --confirm-offline\n' "$ROOT/scripts/measure_m1.sh"
  exit 2
fi
for candidate in "$ROOT"/runtime/m7-second-account.*/projects/offline-lab/.venv/bin/python "$ROOT/projects/offline-lab/.venv/bin/python"; do
  if [[ -x "$candidate" ]] && "$candidate" -B -c 'import fastapi, uvicorn' 2>/dev/null; then
    exec "$candidate" -B "$ROOT/scripts/measure_m1.py" "$@"
  fi
done
echo 'No working offline Python environment found. Use the account whose offline rebuild passed.' >&2
exit 1
