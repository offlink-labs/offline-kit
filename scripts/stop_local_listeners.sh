#!/bin/bash
# Stop only this checkout's browser server; bootstrap stop handles SSD-owned Ollama.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
source "$ROOT/scripts/ssd_mount.sh"
resolve_volume || { echo 'Expected the OFFLINE-KIT checkout below /Volumes/<volume>.' >&2; exit 1; }
EXPECTED_MOUNT="$(mount_identity)" || { echo 'Cannot verify the mounted SSD.' >&2; exit 1; }
check_mount

listener_pid() {
  local port="$1" line pid='' address='' count=0
  local records
  records="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -Fpn 2>/dev/null)" || return 1
  while IFS= read -r line; do
    case "$line" in
      p*) pid="${line#p}"; count=$((count+1)) ;;
      n*) address="${line#n}" ;;
    esac
  done <<< "$records"
  [[ "$count" == 1 && "$pid" =~ ^[0-9]+$ && "$address" == "127.0.0.1:$port" ]] || return 1
  printf '%s\n' "$pid"
}

same_user() {
  [[ "$(ps -p "$1" -o uid= 2>/dev/null | tr -d ' ')" == "$(id -u)" ]]
}

ui_ours() {
  local pid="$1" port="$2" python command cwd
  same_user "$pid" || return 1
  python="$ROOT/projects/offline-lab/.venv/bin/python"
  command="$(ps -p "$pid" -o command= 2>/dev/null)" || return 1
  [[ "$command" == "$python -m offline_kit.cli_server --port $port" ||
     "$command" == "$python -m uvicorn offline_kit.web:app --host 127.0.0.1 --port $port" ]] || return 1
  cwd="$(lsof -nP -a -p "$pid" -d cwd -Fn 2>/dev/null)" || return 1
  [[ "$cwd" == "$(printf 'p%s\nfcwd\nn%s' "$pid" "$ROOT")" ]]
}

wait_for_port() {
  local port="$1" attempt
  for ((attempt=0; attempt<15; attempt++)); do
    lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1 || return 0
    sleep 1
  done
  return 1
}

ui_port="${OFFLINE_KIT_UI_PORT:-8011}"
[[ "$ui_port" =~ ^[0-9]{1,5}$ ]] && ((10#$ui_port >= 1 && 10#$ui_port <= 65535)) || {
  echo 'Invalid OFFLINE_KIT_UI_PORT.' >&2
  exit 1
}
if lsof -nP -iTCP:"$ui_port" -sTCP:LISTEN >/dev/null 2>&1; then
  pid="$(listener_pid "$ui_port")" || { echo "Port $ui_port has an unrecognized listener; leaving it running." >&2; exit 1; }
  ui_ours "$pid" "$ui_port" || { echo "Port $ui_port is not this checkout's UI server; leaving it running." >&2; exit 1; }
  check_mount
  [[ "$(listener_pid "$ui_port")" == "$pid" ]] && ui_ours "$pid" "$ui_port" || {
    echo 'UI server identity changed; no signal sent.' >&2
    exit 1
  }
  printf 'Stopping OFFLINE-KIT UI on port %s.\n' "$ui_port"
  kill -TERM "$pid"
  wait_for_port "$ui_port" || { echo 'UI server is still listening; retry after it shuts down.' >&2; exit 1; }
  for ((attempt=0; attempt<15; attempt++)); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$pid" 2>/dev/null; then
    echo 'UI server is still shutting down; retry after it exits.' >&2
    exit 1
  fi
fi

# Do not stop the host Ollama desktop app or any unrelated listener.
check_mount
