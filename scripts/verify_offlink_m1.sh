#!/bin/bash
# Run from Terminal on the target Mac, with the OFFLINE-KIT SSD mounted.
set -u
set -o pipefail
root="$(cd "$(dirname "$0")/.." && pwd -P)" || exit 1
umask 077
dir="$root/runtime/m1-verification"
mkdir -p "$dir" && report=$(mktemp "$dir/OFFLINK-M1-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX") || exit 1
tmp=$(mktemp -d) || exit 1
pid=''
overall=PASS
result=INCOMPLETE
record() { printf '%s\n' "$*" | tee -a "$report"; }
finish() {
  if [[ -n "$pid" ]]; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  rm -rf "$tmp"
  record "Overall: $result"
  printf 'After closing Safari, use the usual SSD eject procedure to stop any local model service.\nSend this text report: %s\n' "$report"
}
trap finish EXIT
trap 'exit 130' INT TERM HUP
check() {
  record "$1 — $2"
  case "$1" in FAIL) overall=FAIL;; SKIP) [[ "$overall" = PASS ]] && overall=INCOMPLETE;; esac
  return 0
}
ask() {
  local answer note
  while true; do
    printf '\n%s\n[p]ass / [f]ail / [s]kip: ' "$2"
    IFS= read -r answer || exit 2
    case "$answer" in
      p|P) check PASS "$1"; return 0;;
      f|F)
        check FAIL "$1"
        printf 'What happened? A short description is enough. Omit personal content: '
        IFS= read -r note || exit 2
        [[ -z "$note" ]] || record "  Observation: $note"
        return 1;;
      s|S) check SKIP "$1"; return 1;;
    esac
  done
}
offline() {
  local device state
  device=$(networksetup -listallhardwareports 2>/dev/null | awk '/Hardware Port: (Wi-Fi|AirPort)$/{getline; print $2; exit}')
  state=''
  if [[ -n "$device" ]]; then state=$(networksetup -getairportpower "$device" 2>/dev/null); fi
  case "$state" in
    *': Off') record 'Wi-Fi power: off';;
    *': On') check FAIL 'Wi-Fi power is on'; return 1;;
    *) record 'Wi-Fi power unavailable via macOS. Operator confirmation required.';;
  esac
  ask "All networking disconnected ($1)" 'Confirm Wi-Fi is off and Ethernet, tethering and other internet connections are disconnected.'
}
record "OFFLINK manual acceptance • $(date -u)"
printf 'Report started: %s\n' "$report"
chip=$(sysctl -n machdep.cpu.brand_string 2>/dev/null)
ram=$(sysctl -n hw.memsize 2>/dev/null)
record "Hardware: $chip, $ram bytes RAM; macOS $(sw_vers -productVersion)"
if [[ "$chip" = 'Apple M1' && "$ram" = 8589934592 ]]; then check PASS 'Target 8 GB M1'; else check FAIL 'Target 8 GB M1'; fi
offline start || { result="$overall"; exit 1; }

archive=installers/staged/offline-kit-ui-0.1.0.tar.gz
expected=df88b5d466c9bdc7d19c34ff45725efe982bd77811f81502cfff242ad1fc1a88
cd "$root" || exit 1
hash=$(shasum -a 256 "$archive" | awk '{print $1}')
record "Release archive SHA-256: $hash"
if [[ "$hash" != "$expected" ]]; then check FAIL 'Release archive integrity'; result=FAIL; exit 1; fi
check PASS 'Approved release archive'
py="$root/projects/offline-lab/.venv/bin/python"
if ! port=$("$py" -B -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])'); then
  check FAIL 'SSD Python runtime'; result=FAIL; exit 1
fi
url="http://127.0.0.1:$port"
OFFLINE_KIT_LOGIN_OUTPUT_FD=3 OFFLINE_KIT_UI_PORT="$port" bash scripts/serve_ui_offline.sh 3>"$tmp/login" </dev/null >"$tmp/launcher.log" 2>&1 &
pid=$!
fetch() {
  local login_password
  IFS= read -r login_password < "$tmp/login" || return 1
  printf 'user = "kit:%s"\n' "$login_password" | curl --config - --noproxy '*' --silent --fail --max-time 5 "$url$1" -o "$2"
}
printf 'Starting the SSD launcher. This may take a minute.\n'
for ((i=0; i<90; i++)); do
  kill -0 "$pid" 2>/dev/null || break
  fetch /api/health "$tmp/health" && break
  sleep 1
done
if ! kill -0 "$pid" 2>/dev/null || ! fetch /api/health "$tmp/health"; then
  check FAIL 'SSD launcher health'; tail -8 "$tmp/launcher.log"; result=FAIL; exit 1
fi
check PASS 'SSD launcher health'
tar -xzf "$archive" -C "$tmp" ui || exit 1
bundle_ok=yes
files=0
while IFS= read -r -d '' file; do
  rel=${file#"$tmp/ui/"}
  route="/$rel"
  [[ "$rel" = index.html ]] && route=/
  if ! cmp -s "$file" "frontend/dist/$rel" || ! fetch "$route" "$tmp/response" || ! cmp -s "$file" "$tmp/response"; then
    bundle_ok=no
    check FAIL "Installed or served file differs: $rel"
  fi
  files=$((files+1))
done < <(find "$tmp/ui" -type f -print0)
record "Compared $files packaged UI files against installed and served bytes."
if [[ "$bundle_ok" != yes || "$files" -eq 0 ]]; then
  record "Restore the approved UI bundle before running the manual checks."
  result=FAIL
  exit 1
fi
check PASS "Installed and served release files"
printf 'Open %s in Safari. Keep this Terminal open.\n' "$url"
IFS= read -r login_password < "$tmp/login" || exit 1
printf 'Browser login — username kit, password %s\n' "$login_password" >/dev/tty
open -a Safari "$url" || true
record "Requested browser: Safari $(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' /Applications/Safari.app/Contents/Info.plist 2>/dev/null || echo 'version unknown')"
ask 'Brand and navigation' 'Visit Home, Library, Search, Download, Settings and Chat. Verify each renders, the product reads Offline Kit, and the sidebar and tab show the approved O with yellow slash and no dot.'
ask 'Appearance' 'Check Home and Library in light, dark and high contrast. Can you read controls, selected states and keyboard focus in each?'
ask 'Local search and preview' 'Search for a known SSD item, filter the Library, and open a supported local preview. Does the expected content appear?'
ask 'VoiceOver and keyboard' 'Enable VoiceOver (Command-F5). Use the keyboard to navigate the sidebar, filter Library, open a preview and return. Are names, selection and focus clear? Restore your original setting.'
ask 'Offline maps' 'Open an installed map, pan within its coverage and change zoom. Do local tiles render at supported zooms? Skip if no map is installed.'
ask 'Kiwix handoff' 'Open an installed .zim through the product, then open an article in Kiwix. Skip if no archive is installed.'
memory() {
  record "$1 swap: $(sysctl -n vm.swapusage 2>/dev/null || echo unavailable)"
  record "$1 memory pressure level: $(sysctl -n kern.memorystatus_vm_pressure_level 2>/dev/null || echo unavailable)"
}
memory 'Before Chat'
for turn in first warm; do
  printf '\nPrepare a short local Chat prompt. Press Return at Send, then Return again when the reply finishes or you give up (s to skip this turn). '
  IFS= read -r answer || exit 2
  if [[ "$answer" = s ]]; then check SKIP "$turn chat timing"; continue; fi
  start=$SECONDS
  printf 'Waiting for your completion signal... '
  IFS= read -r answer || exit 2
  record "$turn Chat operator-timed interval: $((SECONDS-start)) seconds"
  ask "$turn local Chat" 'Did a complete, relevant local reply appear?'
done
memory 'After Chat'
offline finish || true
result=$overall
[[ "$result" = PASS ]]
