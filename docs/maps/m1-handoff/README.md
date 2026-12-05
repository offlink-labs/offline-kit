# M1 Maps SSD handoff

The [revision 7 handoff](r7/README.md) covers the merged desktop Maps build.

This directory contains the operator materials for the prepared revision 6 SSD. Copy the checklist, results index, environment.sh and preparation/ into /Volumes/OFFLINE-KIT/M1-maps/ to use the drive-relative links. The privately staged map data, wheels, Python distribution and raw test evidence travel on the SSD. The preparation reports referenced by the results index are on that drive.

The revision 6 SSD checkout uses preparation baseline 53545a4e8d781fc9111809fbf4978c3460c06a75 and the exact files pinned in preparation/candidate.sha256. Main now contains the integrated desktop UI and the applied MAP-05 volume collector fix. The patch in this handoff is for restoring the earlier SSD baseline. Use the staged revision 6 build for its recorded test session.

## Restore the dedicated test environment

On a replacement copy of the staged drive, use the following commands from zsh or Bash. Start with an absent target virtual environment. The copied executable lets the MAP-03 runner resolve its interpreter path while retaining the virtual environment. Its dynamic libraries come from the SSD Python distribution. The wheelhouse contains the 17 locked distributions, including the macOS arm64 Python 3.12 pydantic-core wheel.

```sh
source /Volumes/OFFLINE-KIT/M1-maps/environment.sh
BASE="$SSD/offline-kit/python/cpython-3.12.16-macos26-arm64"
VENV="$REPO/projects/offline-lab/.venv"
(
  set -e
  test ! -e "$VENV"
  "$BASE/bin/python3.12" -m venv --without-pip --copies "$VENV"
  for library in "$BASE"/lib/*.dylib; do ln -s "$library" "$VENV/lib/"; done
  "$PY" -m ensurepip
  "$PY" -m pip --isolated --disable-pip-version-check install --no-index --no-cache-dir \
    --require-hashes --find-links "$SSD/M1-maps/wheels" -r "$REPO/requirements-ci.txt"
  "$PY" -m pip check
  bash "$KIT/MAP-02 Acceptance.command" --preflight
)
```

Preparation on the M5 verified the MAP-02 preflight, MAP-01 and MAP-03 prerequisites, 49 Lisbon search cases and 65 focused tests. Target performance, physical recovery and independent review are recorded during the M1 session.
