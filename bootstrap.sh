#!/bin/bash
# OFFLINE-KIT v1.2 macOS bootstrap. Review before use.
set -euo pipefail
ROOT="$(cd -P "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="${1:-help}"
export PATH="$HOME/Applications/Ollama.app/Contents/Resources:/Applications/Ollama.app/Contents/Resources:/opt/homebrew/bin:/usr/local/bin:$PATH"
export OLLAMA_MODELS="$ROOT/models/ollama"
export OLLAMA_HOST="127.0.0.1:11435"
export UV_CACHE_DIR="$ROOT/cache/uv"
# Portable installs may cross filesystem boundaries; copying avoids hardlink fallback.
export UV_LINK_MODE=copy
export UV_PYTHON_INSTALL_DIR="$ROOT/python"
export UV_PYTHON_BIN_DIR="$ROOT/bin"
export PATH="$ROOT/bin:$PATH"
PIDFILE="$ROOT/runtime/ollama.pid"
info() { printf '\n[OFFLINE-KIT] %s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
has() { command -v "$1" >/dev/null 2>&1; }
usage() { cat <<'EOF'
OFFLINE-KIT (macOS Apple Silicon)
 Before using make on a new Mac:
   bash bootstrap.sh developer-tools   Check Git/Make; show offline/online setup steps
   bash bootstrap.sh plan              Read-only plan, even without developer tools
   bash bootstrap.sh storage-check     Verify APFS permissions and links using temporary files
 make plan          Read-only installation plan
 make setup-online  Install missing apps, Python and local models (internet required)
 make setup-offline Use local tools/models; offer staged Ollama installation, no downloads
 make doctor        Diagnose readiness without changes
 make start         Start SSD-owned Ollama server
 make stop          Stop only this checkout's UI and SSD-owned Ollama
 make chat          Chat with local model
 make offline-test  Verify cached Python packages and local model inference
 make index         Incremental SQLite catalog
 make repos-update  Update clean reference repositories
 make library-list  List optional downloadable knowledge packs
EOF
}
check_mac() {
  [[ "$(uname -s)" == 'Darwin' ]] || fail 'setup commands require macOS.'
  [[ "$(uname -m)" == 'arm64' ]] || fail 'This version targets Apple Silicon Macs.'
  local version; version="$(sw_vers -productVersion | cut -d. -f1)"
  (( version >= 14 )) || fail 'Ollama requires macOS 14 or newer. Update macOS before setup.'
}
developer_tools_ready() {
  # /usr/bin/git and /usr/bin/make are launchers even when CLT is absent.
  # Check the selected installation before executing its binaries, avoiding
  # Apple's install-on-first-use launchers during read-only checks.
  local selected
  selected="$(xcode-select -p 2>/dev/null)" || return 1
  [[ -d "$selected" && -x "$selected/usr/bin/git" &&
     -x "$selected/usr/bin/make" ]] || return 1
  "$selected/usr/bin/git" --version >/dev/null 2>&1 &&
    "$selected/usr/bin/make" --version >/dev/null 2>&1
}
developer_tools_hint() {
  warn 'Apple Command Line Tools are missing, unselected, or unusable. Git/Make setup is not ready.'
  printf '  Next step (no make needed): bash %q developer-tools\n' "$ROOT/bootstrap.sh"
  printf '  Normal browser startup and Bash ejection do not require Command Line Tools.\n'
}
developer_tools() {
  if [[ "$(uname -s)" != Darwin ]]; then
    info 'Apple Command Line Tools apply only to macOS.'
    return 0
  fi
  if developer_tools_ready; then
    info 'Developer tools: READY (selected Git and Make execute successfully).'
    xcode-select -p
    return 0
  fi
  developer_tools_hint
  cat <<'EOF'

Already installed but not selected?
  If /Library/Developer/CommandLineTools contains a complete installation, run:
    sudo xcode-select --switch /Library/Developer/CommandLineTools
  For a full Xcode installation, select it in Xcode > Settings > Locations.

Offline: use a verified installer compatible with THIS Mac's macOS version.
EOF
  local python="$ROOT/projects/offline-lab/.venv/bin/python"
  if [[ -x "$python" && -f "$ROOT/scripts/staged_developer_tools.py" ]]; then
    PYTHONDONTWRITEBYTECODE=1 "$python" "$ROOT/scripts/staged_developer_tools.py" ||
      printf 'No verified offline recommendation is available; use the guide below.\n'
  else
    printf 'The SSD Python verifier is unavailable. Follow the offline verification steps in the guide below.\n'
  fi
  cat <<'EOF'

Online alternative (requires internet and your approval in Apple's dialog):
    xcode-select --install
  Click Install, accept Apple's license, and wait for Done.
  If Apple's dialog cannot provide a package, use Apple Developer Downloads:
    https://developer.apple.com/download/all/?q=Command%20Line%20Tools
  Sign in and choose Command Line Tools compatible with your macOS version.

After installation, rerun this check, then verify: git --version; make --version
No installer, download, sudo command, or settings change was run by this check.
EOF
  printf 'Step-by-step guide: %s/docs/COMMAND_LINE_TOOLS.md\n' "$ROOT"
  return 1
}
require_ssd() {
  source "$ROOT/scripts/ssd_mount.sh"
  resolve_volume || fail 'Workspace must be below a mounted /Volumes/<volume> SSD.'
  EXPECTED_MOUNT="$(mount_identity)" || fail 'Cannot verify the mounted SSD; no runtime files were changed.'
}
storage_preflight() {
  require_ssd
  source "$ROOT/scripts/onboarding_storage.sh"
  storage_metadata || return 1
  if [[ "$1" == probe ]]; then storage_probe; fi
}
folders() {
  require_ssd
  mkdir -p "$ROOT"/{models/ollama,projects,repositories,datasets,maps,knowledge/{docs,repos,maps,apps,kiwix,read,music,movies,games},installers,backups,cache/uv,python,bin,runtime,logs,index}
}
free_gb() { df -k "$ROOT" | awk 'NR==2{printf "%.1f GiB",$4/1048576}'; }
status() {
  info "Mount: $ROOT | Free space: $(free_gb)"
  info "OS: $(sw_vers -productVersion 2>/dev/null || echo not-macOS) ($(uname -m))"
  if [[ "$(uname -s)" == Darwin ]]; then
    if developer_tools_ready; then
      info 'Developer tools: READY (selected Git and Make work)'
    else
      developer_tools_hint
    fi
  elif has git; then
    printf '  %-12s %s\n' git "$(command -v git)"
  fi
  for app in brew uv ollama; do
    if has "$app"; then printf '  %-12s %s\n' "$app" "$(command -v "$app")"; else printf '  %-12s MISSING\n' "$app"; fi
  done
  if [[ -e '/Applications/Visual Studio Code.app' || -e "$HOME/Applications/Visual Studio Code.app" ]]; then info 'VS Code: present'; elif [[ -e '/Applications/Cursor.app' || -e "$HOME/Applications/Cursor.app" ]]; then info 'Cursor: present'; else warn 'No VS Code or Cursor application detected'; fi
  if [[ -d "$OLLAMA_MODELS/manifests" ]]; then info 'Local model manifests: detected'; else info 'Local model manifests: not yet downloaded'; fi
}
plan() {
  status
  if [[ "$ROOT" == /Volumes/* ]]; then
    storage_preflight metadata
  else
    info 'Storage check deferred. Run the plan from the mounted external drive to verify APFS compatibility.'
  fi
  cat <<EOF

setup-online will:
  0. Require working Apple Command Line Tools before networking or installation.
  1. Create folders under $ROOT (no erase or deletion).
  2. Install missing Homebrew after confirmation; install missing git, uv, ollama.
  3. Install VS Code only if neither VS Code nor Cursor is present.
  4. Install Python 3.12 onto the SSD and create a sample FastAPI/DuckDB env.
  5. Start localhost-only Ollama on port 11435 with models on the SSD; host Ollama on 11434 can stay running.
  6. Download gemma3:1b (~0.8 GB) and qwen2.5-coder:3b (~1.9 GB).

It will NOT auto-download the large Wikipedia/maps/medical archives.
After setup-online completes, run make library-list and make library-plan PACK=programming when ready.
start/setup-offline offer a confirmed, verified staged Ollama installation if missing.
No other apps or models are installed or downloaded by offline startup.
EOF
}
ensure_brew() {
  if has brew; then return; fi
  info 'Homebrew is missing; its official installation requires approval and may prompt for administrator credentials.'
  printf 'Download and run the official Homebrew installer? [y/N] '
  local answer; read -r answer || true
  [[ "$answer" == [yY]* ]] || fail 'Homebrew install declined. Install it yourself and rerun setup-online.'
  local file="$ROOT/installers/homebrew-install.sh"
  curl --fail --location --show-error --silent --retry 2 -o "$file" https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh
  /bin/bash "$file"
  [[ -x /opt/homebrew/bin/brew ]] || fail 'Homebrew not found after installation.'
  eval "$(/opt/homebrew/bin/brew shellenv)"
}
install_apps() {
  ensure_brew
  for app in git uv ollama; do
    if has "$app"; then info "$app already installed"; else info "Installing $app"; brew install "$app"; fi
  done
  if [[ ! -d '/Applications/Visual Studio Code.app' && ! -d "$HOME/Applications/Visual Studio Code.app" && ! -d '/Applications/Cursor.app' && ! -d "$HOME/Applications/Cursor.app" ]]; then
    info 'Installing VS Code (no editor detected)'
    brew install --cask visual-studio-code
  fi
}
seed_python() {
  local p="$ROOT/projects/offline-lab"
  mkdir -p "$p"
  [[ -e "$p/pyproject.toml" ]] || cp "$ROOT/templates/pyproject.toml" "$p/pyproject.toml"
  [[ -e "$p/main.py" ]] || cp "$ROOT/templates/main.py" "$p/main.py"
  (cd "$p" && uv python install 3.12 && uv sync --python 3.12)
}
server_active() { curl -sS --max-time 2 --fail http://127.0.0.1:11435/api/tags >/dev/null 2>&1; }
environment_setting_matches() {
  # ps flattens argv/environment. Require a whole assignment, not a path prefix.
  local data=" $1" setting=" $2=$3" remainder
  [[ "$data" == *"$setting"* ]] || return 1
  remainder="${data#*"$setting"}"
  [[ -z "$remainder" || "$remainder" =~ ^\ [a-zA-Z_][a-zA-Z0-9_]*= ]]
}
server_ours() {
  [[ -f "$PIDFILE" && ! -L "$PIDFILE" ]] || return 1
  local pid owner executable command environment expected_host
  expected_host="${2:-$OLLAMA_HOST}"
  pid="${1:-$(cat "$PIDFILE")}"
  [[ "$pid" =~ ^[0-9]+$ ]] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  owner="$(ps -p "$pid" -o uid= | tr -d ' ')" || return 1
  [[ "$owner" == "$(id -u)" ]] || return 1
  executable="$(ps -p "$pid" -o comm=)" || return 1
  [[ "${executable##*/}" == ollama ]] || return 1
  command="$(ps -p "$pid" -o command=)" || return 1
  [[ "$command" == 'ollama serve' || "$command" == "$executable serve" ]] || return 1
  environment="$(ps eww -p "$pid" -o command=)" || return 1
  environment_setting_matches "$environment" OLLAMA_MODELS "$OLLAMA_MODELS" &&
    environment_setting_matches "$environment" OLLAMA_HOST "$expected_host"
}
ensure_ollama() {
  if has ollama; then return; fi
  local python="$ROOT/projects/offline-lab/.venv/bin/python"
  [[ -x "$python" ]] || fail 'Ollama is missing and the SSD Python environment is unavailable. Restore the offline Python runtime before automated app setup.'
  info 'Ollama is not installed on this Mac. The staged ZIP can be installed locally after confirmation.'
  "$python" "$ROOT/scripts/install_ollama_offline.py" || fail 'Offline Ollama setup did not complete. Library browsing remains available; rerun start to retry.'
  hash -r
  has ollama || fail 'Ollama setup finished but its command is unavailable. Check your home Applications folder.'
}
owned_listener_ready() {
  server_active && server_ours || return 1
  local listeners
  listeners="$(lsof -nP -iTCP:11435 -sTCP:LISTEN -Fp 2>/dev/null | awk '/^p[0-9]+$/')" || return 1
  [[ "$listeners" == "p$(cat "$PIDFILE")" ]]
}
check_ollama_port() {
  if server_ours "" "127.0.0.1:11434"; then
    fail 'An older SSD-owned Ollama instance is still running. Run bash bootstrap.sh stop, then retry; host Ollama is not stopped.'
  fi
  if owned_listener_ready; then return; fi
  if server_active || lsof -nP -iTCP:11435 -sTCP:LISTEN >/dev/null 2>&1; then
    fail 'Offline Kit port 11435 is occupied. Inspect with lsof -nP -iTCP:11435 -sTCP:LISTEN; no process was stopped. Host Ollama on port 11434 can remain running.'
  fi
}
start() {
  storage_preflight metadata || return 1
  folders
  check_ollama_port
  if owned_listener_ready; then info 'SSD-owned Ollama already running'; return; fi
  if [[ "$MODE" == start-chat ]]; then
    has ollama || fail "Install Ollama on this Mac to run the SSD model."
    export OLLAMA_NO_CLOUD=1
  else
    ensure_ollama
  fi
  check_mount
  if ! server_ours; then
    rm -f "$PIDFILE"
    info "Starting local Ollama with storage $OLLAMA_MODELS"
    nohup ollama serve >"$ROOT/logs/ollama.log" 2>&1 </dev/null &
    echo "$!" > "$PIDFILE"
  fi
  for ((i=0;i<60;i++)); do
    if owned_listener_ready; then info 'Ollama running at http://127.0.0.1:11435'; return; fi
    sleep 0.5
  done
  fail "Ollama did not start; inspect $ROOT/logs/ollama.log"
}
stop() {
  require_ssd
  local pid='' attempt expected_host="$OLLAMA_HOST"
  [[ ! -f "$PIDFILE" ]] || pid="$(cat "$PIDFILE")"
  if ! server_ours "$pid" && server_ours "$pid" "127.0.0.1:11434"; then expected_host="127.0.0.1:11434"; fi
  if server_ours "$pid" "$expected_host"; then
    check_mount
    server_ours "$pid" "$expected_host" || fail 'Ollama process identity changed; no signal was sent.'
    info 'Stopping toolkit-managed Ollama process'
    kill "$pid"
    for ((attempt=0; attempt<15; attempt++)); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 1
    done
    if kill -0 "$pid" 2>/dev/null; then
      fail 'Ollama is still shutting down. Its PID record is retained; wait and retry stop before ejecting.'
    fi
  else
    info 'No toolkit-managed Ollama process detected'
  fi
  check_mount
  rm -f "$PIDFILE"
}
model_available() { ollama show "$1" >/dev/null 2>&1; }
existing_server_safe_for_test() {
  local listener tags
  listener="$(lsof -nP -iTCP:11435 -sTCP:LISTEN -F pcun)" || return 1
  OLLAMA_LISTENER="$listener" python3 - <<'PY' || return 1
import os
import sys

records = []
for line in os.environ['OLLAMA_LISTENER'].splitlines():
    if line.startswith('p'):
        records.append({'pid': line[1:]})
    elif records and line[0] in 'cun':
        records[-1][line[0]] = line[1:]
if len(records) != 1 or records[0].get('c') != 'ollama' or \
        records[0].get('u') != str(os.getuid()) or \
        records[0].get('n') != '127.0.0.1:11435':
    sys.exit('port 11435 is not owned by one local-user Ollama loopback listener')
PY
  tags="$(curl -fsS --max-time 3 http://127.0.0.1:11435/api/tags)" || return 1
  OLLAMA_TAGS="$tags" python3 - "$OLLAMA_MODELS" <<'PY' || return 1
import hashlib
import json
import os
from pathlib import Path
import re
import sys

store = Path(sys.argv[1]).resolve(strict=True)
manifest_path = store / 'manifests/registry.ollama.ai/library/gemma3/1b'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
digest_pattern = re.compile(r'sha256:([0-9a-f]{64})\Z')
layers = [manifest['config'], *manifest['layers']]
for layer in layers:
    match = digest_pattern.fullmatch(layer['digest'])
    if not match:
        sys.exit('invalid local Gemma layer digest')
    blob = store / 'blobs' / ('sha256-' + match.group(1))
    if not blob.is_file() or blob.is_symlink():
        sys.exit('missing or symlinked local Gemma layer')
    hasher = hashlib.sha256()
    with blob.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            hasher.update(chunk)
    if hasher.hexdigest() != match.group(1):
        sys.exit('local Gemma layer hash mismatch')
model_layer = next(layer for layer in manifest['layers']
                   if layer['mediaType'] == 'application/vnd.ollama.image.model')
model_digest = next(layer['digest'] for layer in manifest['layers']
                    if layer['mediaType'] ==
                    'application/vnd.docker.distribution.manifest.v2+json')
tags = json.loads(os.environ['OLLAMA_TAGS'])
matches = [item for item in tags.get('models', [])
           if item.get('name') == 'gemma3:1b'
           and isinstance(item.get('digest'), str)
           and re.fullmatch(r'(?:sha256:)?[0-9a-f]{64}', item['digest'])
           and item['digest'].removeprefix('sha256:') == model_digest.removeprefix('sha256:')]
if len(matches) != 1 or not model_layer:
    sys.exit('local Gemma manifest does not match the Ollama service')
PY
}
offline_test_server() {
  if server_active; then
    if server_ours; then info 'SSD-owned Ollama already running'; return; fi
    existing_server_safe_for_test || fail 'Existing Ollama service failed loopback or SSD model verification.'
    info 'Existing loopback Ollama service matches the verified SSD Gemma model'
    return
  fi
  if lsof -nP -iTCP:11435 -sTCP:LISTEN >/dev/null 2>&1; then
    fail 'Port 11435 is occupied by a service that did not pass the local Ollama API check.'
  fi
  start
}
models_online() {
  local m
  for m in gemma3:1b qwen2.5-coder:3b; do
    if model_available "$m"; then info "Model already downloaded: $m"; else info "Downloading $m"; ollama pull "$m"; fi
  done
}
smoke() {
  model_available gemma3:1b || fail 'gemma3:1b not found in SSD model store.'
  local response
  response="$(curl -sS --fail --max-time 120 -H 'Content-Type: application/json' -d '{"model":"gemma3:1b","prompt":"Reply READY only","stream":false,"options":{"num_predict":16}}' http://127.0.0.1:11435/api/generate)" || fail 'Local inference failed.'
  [[ "$response" == *'"response"'* ]] || fail 'No response field from local inference.'
  info 'Local AI response verified.'
}
python_offline() {
  if ! has uv || [[ ! -e "$ROOT/projects/offline-lab/uv.lock" ]]; then warn 'Python offline environment not ready'; return 1; fi
  (cd "$ROOT/projects/offline-lab" && uv run --offline --frozen python -c 'import duckdb,fastapi; print("Python environment: OK")')
}
case "$MODE" in
  help|--help|-h) usage ;;
  plan) plan ;;
  storage-check) storage_preflight probe ;;
  developer-tools) developer_tools ;;
  setup-online)
    check_mac
    if ! developer_tools_ready; then
      developer_tools
      exit 1
    fi
    storage_preflight probe
    curl --fail --silent --head --connect-timeout 5 --max-time 10 https://brew.sh/ >/dev/null || fail 'Network connection required for setup-online.'
    check_ollama_port
    folders; install_apps; seed_python; start; models_online; smoke
    "$ROOT/projects/offline-lab/.venv/bin/python" "$ROOT/scripts/index.py" run
    info 'Online setup complete. Open the app and search for Moonberry Express.' ;;
  setup-offline)
    check_mac; storage_preflight probe; folders; start; smoke; python_offline || warn 'Python environment test incomplete'
    info 'Local AI ready. No downloads initiated.' ;;
  doctor) status; if server_active; then if server_ours; then info 'Local Ollama API: running on SSD'; else warn 'Local Ollama API is not owned by OFFLINE-KIT'; fi; else info 'Local Ollama API: stopped'; fi ;;
  offline-test) offline_test_server; smoke; python_offline ;;
  start|start-chat) check_mac; start ;;
  stop) stop ;;
  chat) check_mac; start; model="${2:-gemma3:1b}"; model_available "$model" || fail "Missing model $model (download while online)."; ollama run "$model" ;;
  *) usage; fail "Unknown command: $MODE" ;;
esac
