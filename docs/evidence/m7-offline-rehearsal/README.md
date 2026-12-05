# Disposable offline rebuild evidence

Recorded 2026-11-13 on the development M5, macOS 26.4.1 arm64.
See [the acceptance record and corrected procedure](../../M7_OFFLINE_REHEARSAL.md).

- `python.json`: verified inputs, isolated runtime, installed package versions,
  import/query results and unchanged project hashes.
- `python-empty-cache-failure.log`: the initial frozen-sync failure with a fresh
  cache; `python-rebuild.log` records the corrected hash-checked wheel install.
- `python-commands.sh`: exact corrected commands for the prepared temporary
  Python tree. This is a historical command record, not a standalone installer;
  runtime, uv, wheelhouse, config and smoke scripts must already be prepared.
- `frontend.json`: input/source/output digests and command results. All ten
  output files match the staged bundle. `frontend-commands.py.txt` records the
  preparation and execution; package install/build logs are separate.
- `runtime.json`: actual API/static/model results using reconstructed components.
  `runtime-check.py.txt` and `runtime-launch.txt` capture the harness and sanitized
  launch environment. The harness expects the prepared tree, synthetic source,
  copied models, `serve.py`, and fresh catalog/UI state, and stops only its children.
- `deny-network.sb`: package reconstruction denies all network operations.
  `loopback.sb`: runtime permits localhost only; external connections are denied.
- `index-run.log` / `index-verify.log`: successful final run creates and verifies
  the new synthetic catalog.

Absolute temporary paths describe this run, not permanent install locations.
Artifacts, project lock contents, generated model keys, full model logs, chat
answers and personal source data are not copied here. Network checks use a
numeric documentation address and require immediate EPERM under the sandbox;
no internet response is used as evidence. This is not a browser network audit,
physical network disconnection, host installer run, or M1 performance result.
