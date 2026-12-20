#!/bin/zsh
set -eu
cd "${0:A:h}"
python="$HOME/OFFLINK-Test/m1-38/.venv313/bin/python"
[[ -x "$python" ]] || { echo 'The local OFFLINK Python and browser environment is missing.'; exit 1; }
exec "$python" -IBu "$PWD/browser.py" "Offline-Kit-Library" "$@"
