#!/bin/bash
# Normal macOS ejection only. Never force-unmount or kill unrelated apps.
set -euo pipefail
if [[ "${1:-}" != --staged ]]; then
  [[ $# == 0 || ( $# == 1 && ( "$1" == --release-ai-helpers || "$1" == --keep-ai-helpers ) ) ]] || { echo 'Usage: eject_offline.sh [--keep-ai-helpers]' >&2; exit 1; }
  RELEASE_AI_HELPERS=1
  [[ "${1:-}" != --keep-ai-helpers ]] || RELEASE_AI_HELPERS=0
  ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
  source "$ROOT/scripts/ssd_mount.sh"
  resolve_volume || { echo 'Expected the OFFLINE-KIT checkout below /Volumes/<volume>.' >&2; exit 1; }
  EXPECTED_MOUNT="$(mount_identity)" || { echo 'Cannot verify the mounted SSD. Ejection cancelled.' >&2; exit 1; }
  STAGE_DIR="$(cd "${TMPDIR:-/tmp}" && pwd -P)"
  [[ "$STAGE_DIR" != "$VOLUME" && "$STAGE_DIR" != "$VOLUME/"* ]] || { echo 'Temporary directory must be off the SSD.' >&2; exit 1; }
  STAGED="$(mktemp "$STAGE_DIR/offline-kit-eject.XXXXXX")"
  cat "$ROOT/scripts/ssd_mount.sh" "${BASH_SOURCE[0]}" > "$STAGED"
  cd "$STAGE_DIR"
  exec /bin/bash "$STAGED" --staged "$ROOT" "$RELEASE_AI_HELPERS" "$EXPECTED_MOUNT"
fi
[[ "${BASH_SOURCE[0]}" == "$(cd "${TMPDIR:-/tmp}" && pwd -P)"/offline-kit-eject.* && $# == 4 && "$3" =~ ^[01]$ ]] || { echo 'Use the script without internal arguments.' >&2; exit 1; }
ROOT="$2"
RELEASE_AI_HELPERS="$3"
EXPECTED_MOUNT="$4"
DEVICE="${EXPECTED_MOUNT%%:*}"
resolve_volume || { echo 'Invalid staged workspace.' >&2; exit 1; }
trap 'rm -f "${BASH_SOURCE[0]}"' EXIT
check_mount
fresh_terminal_retry() {
  printf 'SSD remains mounted. Do not unplug yet. Open a new Terminal window at home with:\nopen -a Terminal "$HOME"\nSave work and close the blocking tab. In the new window run:\ncd ~\nbash "%s/scripts/eject_offline.sh"\n' "$ROOT" >&2
}
# A parent shell/make on the volume would block our own ejection.
ancestor=$PPID
while [[ "$ancestor" =~ ^[0-9]+$ ]] && (( ancestor > 1 )); do
  cwd="$(lsof -a -p "$ancestor" -d cwd -Fn 2>/dev/null || true)"
  on_volume=0
  while IFS= read -r reference; do
    [[ "$reference" == "n$VOLUME" || "$reference" == "n$VOLUME/"* ]] && on_volume=1
  done <<< "$cwd"
  if [[ "$on_volume" == 1 ]]; then
    echo 'A parent process in this terminal still holds the SSD.' >&2
    fresh_terminal_retry
    exit 1
  fi
  ancestor="$(ps -p "$ancestor" -o ppid= | tr -d ' ' || true)"
done
# The private map trial can run from the sibling M1 checkout.
map_server_identity() {
  local pid="$1" expected="$2" executable current cwd directory
  executable="$(ps -p "$pid" -o comm=)" || return 1
  case "${executable##*/}" in Python|python|python3|python3.[0-9]*) ;; *) return 1 ;; esac
  current="$(ps -p "$pid" -o command=)" || return 1
  [[ "$current" == "$expected" && "$current" == "$executable "* ]] || return 1
  local pattern='^apps/pwa/maps/serve_private\.py apps/pwa/dist apps/pwa/private-trial --address [0-9.]+ --port [0-9]+$'
  [[ "${current#"$executable "}" =~ $pattern ]] || return 1
  [[ "$(ps -p "$pid" -o uid= | tr -d ' ')" == "$(id -u)" ]] || return 1
  cwd="$(lsof -nP -a -p "$pid" -d cwd -Ffn 2>/dev/null)" || return 1
  for directory in "$ROOT" "$VOLUME/offline-kit-main"; do
    [[ "$cwd" == "$(printf 'p%s\nfcwd\nn%s' "$pid" "$directory")" &&
       -f "$directory/apps/pwa/maps/serve_private.py" ]] && return 0
  done
  return 1
}
processes="$(ps -axo pid=,uid=,command=)" || { echo 'Cannot inspect running services; ejection cancelled.' >&2; exit 1; }
while read -r pid owner command; do
  [[ "$owner" == "$(id -u)" ]] || continue
  prefix="$ROOT/projects/offline-lab/.venv/bin/python -m uvicorn offline_kit.web:app --host 127.0.0.1 --port "
  cli_prefix="$ROOT/projects/offline-lab/.venv/bin/python -m offline_kit.cli_server --port "
  [[ "$command" != "$cli_prefix"* ]] || prefix="$cli_prefix"
  if [[ "$command" == "$prefix"* ]]; then
    port="${command#"$prefix"}"
    [[ "$port" =~ ^[0-9]+$ ]] || continue
    current="$(ps -p "$pid" -o command= || true)"
    [[ "$current" == "$command" ]] || continue
    service='UI'
  elif [[ "$command" == *' apps/pwa/maps/serve_private.py '* ]] && map_server_identity "$pid" "$command"; then
    service='private map trial server'
  else
    continue
  fi
  check_mount
  printf 'Stopping OFFLINE-KIT %s (PID %s).\n' "$service" "$pid"
  kill -TERM "$pid"
  for ((attempt=0; attempt<15; attempt++)); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  if kill -0 "$pid" 2>/dev/null; then
    echo "$service is still shutting down. Ejection cancelled; retry when its work finishes." >&2
    exit 1
  fi
done <<< "$processes"
check_mount
bash "$ROOT/bootstrap.sh" stop
check_mount
# Toolkit services must stop successfully before releasing blockers or ejecting.
# Release only same-user ChatGPT/Codex REPLs or idle app-owned shells with a cwd-only
# reference to this volume. Never signal the host app, general Node or file users.
helper_identity() {
  local pid="$1" owner parent executable parent_executable references cwd app signal=TERM command state
  read -r owner parent < <(ps -p "$pid" -o uid=,ppid=)
  [[ "$owner" == "$(id -u)" && "$parent" =~ ^[0-9]+$ ]] || return 1
  executable="$(ps -p "$pid" -o comm=)" || return 1
  parent_executable="$(ps -p "$parent" -o comm=)" || return 1
  case "$executable" in
    /Applications/ChatGPT.app/Contents/Resources/cua_node/bin/node_repl|/Applications/Codex.app/Contents/Resources/cua_node/bin/node_repl)
      app="${executable%/Contents/Resources/cua_node/bin/node_repl}"
      [[ "$parent_executable" == "$app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex" ]] || return 1
      ;;
    /Library/Frameworks/Python.framework/Versions/*/Resources/Python.app/Contents/MacOS/Python)
      # Codex's Python execution helper can keep the SSD mounted through cwd alone.
      # Match only the framework interpreter launched directly by CodexCLI.
      [[ "$parent_executable" == /Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex ||
         "$parent_executable" == /Applications/Codex.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex ]] || return 1
      ;;
    /bin/zsh|/bin/bash)
      # Only a directly app-owned, sleeping bare shell with no running/stopped jobs.
      # Never close Terminal/iTerm shells or shells executing a command/script.
      case "$parent_executable" in
        /Applications/ChatGPT.app/Contents/MacOS/ChatGPT|/Applications/Codex.app/Contents/MacOS/Codex) ;;
        *) return 1 ;;
      esac
      command="$(ps -p "$pid" -o command=)" || return 1
      [[ "$command" == "$executable" ]] || return 1
      state="$(ps -p "$pid" -o stat= | tr -d ' ')"
      [[ "$state" == S* ]] || return 1
      if pgrep -P "$pid" >/dev/null 2>&1; then return 1; else
        [[ $? == 1 ]] || return 1
      fi
      signal=HUP
      ;;
    *) return 1 ;;
  esac
  references="$(lsof -nP -a -p "$pid" -Ffn "$VOLUME" 2>/dev/null)" || return 1
  cwd="$(printf '%s\n' "$references" | sed -n 's/^n//p')"
  [[ "$cwd" == "$VOLUME" || "$cwd" == "$VOLUME/"* ]] || return 1
  [[ "$references" == "$(printf 'p%s\nfcwd\nn%s' "$pid" "$cwd")" ]] || return 1
  printf '%s:%s:%s:%s' "$signal" "$owner" "$parent" "$executable"
}
if [[ "$RELEASE_AI_HELPERS" == 1 ]]; then
  holders="$(lsof -t -a -d cwd "$VOLUME" 2>/dev/null || true)"
  for pid in $holders; do
    [[ "$pid" =~ ^[0-9]+$ ]] || continue
    identity="$(helper_identity "$pid")" || continue
    [[ "$(helper_identity "$pid")" == "$identity" ]] || continue
    check_mount
    signal="${identity%%:*}"
    printf 'Releasing AI helper/idle app terminal PID %s (temporary execution state will reset).\n' "$pid"
    kill -"$signal" "$pid" || continue
    for ((attempt=0; attempt<10; attempt++)); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 1
    done
    if kill -0 "$pid" 2>/dev/null; then
      echo 'AI helper did not exit; no force was used. Close its session and retry.' >&2
      exit 1
    fi
  done
fi
shell_cwd_on_ssd() {
  local reference
  while IFS= read -r reference; do
    [[ "$reference" == "n$VOLUME" || "$reference" == "n$VOLUME/"* ]] && return 0
  done < <(lsof -nP -a -p "$1" -d cwd -Fn 2>/dev/null)
  return 1
}
# Allow graceful service shutdown; diskutil itself refuses busy volumes.
for ((attempt=0; attempt<3; attempt++)); do
  check_mount
  if report="$(diskutil eject "$DEVICE" 2>&1)"; then
    echo 'OFFLINE-KIT ejected. Safe to unplug.'
    exit 0
  fi
  printf '%s\n' "$report" >&2
  if [[ "$report" =~ dissented\ by\ PID\ ([0-9]+)\ \(/bin/(zsh|bash)\) ]]; then
    shell_pid="${BASH_REMATCH[1]}"
    if shell_cwd_on_ssd "$shell_pid"; then
      tty="$(ps -p "$shell_pid" -o tty= | tr -d ' ' || true)"
      printf 'Shell PID %s has its working directory on the SSD. In its tab (echo $$ prints the shell PID), run cd ~.\n' "$shell_pid" >&2
      if [[ "$tty" =~ ^ttys[0-9]+$ ]]; then
        printf 'Its terminal is /dev/%s (run tty to identify it).\n' "$tty" >&2
      fi
      current_tty="$(ps -p "$$" -o tty= | tr -d ' ' || true)"
      if [[ "$tty" == "$current_tty" || "$attempt" == 2 ]]; then
        echo 'SSD remains mounted. Retry eject after changing that directory.' >&2
        exit 1
      fi
      echo 'Waiting up to 60 seconds for the shell to leave the SSD. Do not unplug yet.' >&2
      deadline=$((SECONDS + 60))
      while shell_cwd_on_ssd "$shell_pid"; do
        if (( SECONDS >= deadline )); then
          echo 'SSD remains mounted. Retry eject after changing that directory.' >&2
          exit 1
        fi
        sleep 1
      done
      continue
    fi
  fi
  if [[ "$report" =~ dissented\ by\ PID\ ([0-9]+)\ \(/usr/bin/login\) ]]; then
    login_pid="${BASH_REMATCH[1]}"
    tty="$(ps -p "$login_pid" -o tty= | tr -d ' ' || true)"
    if [[ ! "$tty" =~ ^ttys[0-9]+$ ]]; then
      printf 'The login session with PID %s is blocking eject.\n' "$login_pid" >&2
      fresh_terminal_retry
      exit 1
    fi
    printf 'The blocking terminal is /dev/%s (run tty to identify its tab).\n' "$tty" >&2
    current_tty="$(ps -p "$$" -o tty= | tr -d ' ' || true)"
    if [[ "$tty" == "$current_tty" || -z "$current_tty" || "$attempt" == 2 ]]; then
      fresh_terminal_retry
      exit 1
    fi
    echo 'Save work and close that tab. Waiting up to 60 seconds to retry eject. Do not unplug yet.' >&2
    for ((second=0; second<60; second++)); do
      [[ "$(ps -p "$login_pid" -o comm= || true)" == /usr/bin/login ]] || break
      sleep 1
    done
    if [[ "$(ps -p "$login_pid" -o comm= || true)" == /usr/bin/login ]]; then
      printf 'SSD remains mounted. After closing /dev/%s, rerun eject here.\n' "$tty" >&2
      exit 1
    fi
    continue
  fi
  (( attempt == 2 )) || sleep 2
done
echo 'SSD remains mounted. Close files and terminals using it. Do not unplug yet.' >&2
printf 'Finish active AI work and close the remaining file users, then retry from Terminal:\ncd ~\nbash "%s/scripts/eject_offline.sh"\nVerified directory-only AI helpers are released automatically.\n' "$ROOT" >&2
lsof -n -d cwd 2>/dev/null | grep -F "$VOLUME" >&2 || true
exit 1
