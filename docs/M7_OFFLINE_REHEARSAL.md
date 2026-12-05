# M7 step 2 — Disposable offline rebuild rehearsal

**Current status (2026-11-14):** This is a historical slice record. Subsequent
[M1 acceptance](M7_M1_ACCEPTANCE.md) closed M7 for its recorded scope. See the
[private v1.3.0 baseline](PRIVATE_RELEASE_BASELINE.md) for final release notes
and the refreshed backup; earlier pending-gate statements below describe the
state at the time of this slice.

Date: 2026-11-13. Authorized after the M1 inventory passed 13/13 checks.
This run uses the development M5 on macOS 26.4.1; it cannot establish clean-M1
host installation or the final 8 GB hardware gate.

## Plan and boundaries

- Verify staged artifact hashes before extraction/execution.
- Restore the staged Python runtime and uv into a new temporary tree. Copy only
  the operational project definition and lock, with a fresh environment/cache.
- Restore Node, the pinned npm CLI and its staged cache in a separate tree.
  Copy frontend source without existing dependencies or build output, then run
  the locked offline install and build.
- Enforce process-level network denial for package reconstruction and allow
  only loopback for runtime checks. Confirm a non-loopback connection is denied;
  do not change the host's network settings or use an external network probe.
- Rebuild a synthetic catalog, serve the reconstructed UI/Python app, and run
  staged Ollama with a disposable copy of the verified Gemma model. Use the
  fixed loopback port only if free; stop only services started by this run.
- Record commands, outputs, isolation limits and any fixes. Run appropriate
  regression checks after changes.

Use `/private/tmp/offline-kit-m7-rehearsal.*`, not the working SSD environment.
No host installer, production service stop, online package fallback, personal
content copy, or replacement of the production UI/model/catalog is part of this
rehearsal. The CLT 27.2 installer requires a newer OS than the development Mac;
its target installation stays in the M1 acceptance checklist.

## Results

**Passed: disposable component reconstruction and runtime smoke.** The working
SSD environment and production UI bundle were not replaced. No download or host
installation was performed. The network stayed enabled for the rest of the Mac;
macOS sandbox restrictions denied network operations in rebuild subprocesses and
allowed only loopback in runtime subprocesses.

| Check | Result |
| --- | --- |
| Python restored from staged archive | CPython 3.12.16 arm64, uv 0.13.7; venv/interpreter/site-packages confined to disposable tree |
| Fresh Python dependency install | All 15 locked packages installed from verified local wheels; final frozen sync passed |
| Python runtime smoke | SSL/FastAPI/Uvicorn imports, SQLite FTS5 query and DuckDB query passed |
| Frontend clean install/build | Staged Node 22.12.0 and npm 11.6.2; 23 packages installed offline; TypeScript/Vite passed |
| UI reproducibility | All 10 rebuilt files exactly match the staged M6 archive; source and locks unchanged |
| Network enforcement | Non-loopback connect denied immediately with EPERM; package managers ran under deny-all policy |
| Fresh catalog | One synthetic source newly indexed, zero errors; integrity verification passed |
| Rebuilt service | All 10 static files served with matching bytes; catalog search and preview passed |
| Actual offline model | Staged Ollama 0.40.16, code signature passed; only copied Gemma 3 1B model available |
| Cited Chat | Synthetic source fact answered correctly with one citation; 0.596s observed on this M5 run |
| Privacy/refusal | Chat and conversation responses were no-store; conversation metadata persisted in disposable UI state; unsupported query refused |
| Cleanup | Owned processes reaped; ports 11434 and 18017 returned ECONNREFUSED; original and copied model components retain expected hashes |

The timing is a single synthetic M5 observation, not an M1 latency or memory
benchmark. API/static serving was checked; a new browser/VoiceOver/network audit
was not performed. M6 browser acceptance still applies to the identical UI bytes.

## Recovery issue found and fixed

The earlier instruction to use `uv sync --offline --frozen --no-index
--find-links ...` by itself was insufficient with an empty cache. Registry URLs
remain pinned in `uv.lock`; uv attempted to resolve the pinned DuckDB URL and
correctly refused because its cache was empty and networking was disabled.
The wheel was already staged. No new dependency or network access was needed.

The corrected procedure exports hash-pinned requirements from the frozen lock,
installs only the local wheels into a new venv, then confirms the result with
frozen sync. Use explicit paths to the **verified, extracted** uv and Python and
the copied project definition/lock. In a prepared disposable tree:

```sh
# TASK_DIR is the disposable Python tree; never point it at the working project.
PYTHON_RUNTIME="$TASK_DIR/runtime/cpython-3.12.16-macos26-arm64/bin/python3.12"
UV_TOOL="$TASK_DIR/tools/uv-aarch64-apple-darwin/uv"
# offline() is the env-isolated, deny-network wrapper in the saved command record.
cd "$TASK_DIR/project"
offline "$UV_TOOL" --no-config --quiet export --offline --frozen --no-emit-project \
  --format requirements-txt --output-file "$TASK_DIR/requirements.lock.txt"
offline "$UV_TOOL" --no-config venv --python "$PYTHON_RUNTIME" .venv
offline "$UV_TOOL" --no-config pip sync --offline --no-index --require-hashes \
  --find-links "$TASK_DIR/wheelhouse" --python "$TASK_DIR/project/.venv/bin/python" \
  "$TASK_DIR/requirements.lock.txt"
offline "$UV_TOOL" --no-config sync --offline --frozen --no-index \
  --find-links "$TASK_DIR/wheelhouse" --python "$PYTHON_RUNTIME"
```

The complete tested wrapper is in [python-commands.sh](evidence/m7-offline-rehearsal/python-commands.sh).
It sets a fresh explicit uv cache, disables Python downloads/user site packages,
and denies network operations at the OS level. The requirements export and
original ignored lock contents remain local; only hashes, package versions and
non-sensitive command evidence are tracked. Do not use this command record as a
standalone installer: the disposable runtime/tools/wheelhouse/project paths must
first be populated from the verified staged artifacts.

For frontend reconstruction, extract only the verified Node/npm/cache archives,
copy tracked frontend source into a fresh directory without `node_modules` or
`dist`, use a new HOME and restored cache, and invoke the pinned CLI explicitly:

```sh
"$NODE_TOOL" "$NPM_CLI" ci --offline --no-audit --no-fund
"$NODE_TOOL" "$NPM_CLI" run build
```

Run both inside the deny-network wrapper with staged Node's directory first in
PATH. Use **separate empty files** for `npm_config_userconfig` and
`npm_config_globalconfig`; npm rejects using `/dev/null` for both. The full
[tested preparation and commands](evidence/m7-offline-rehearsal/frontend-commands.py.txt)
record the clean environment, hash checks and safe archive extraction.

## Runtime isolation and evidence

The temporary runtime copied tracked app/scripts, the rebuilt frontend, the
staged signed Ollama app and verified Gemma components. It indexed a short CC0
synthetic source; no personal knowledge/catalog/chat data was copied. The
reconstructed Python environment served the real app without injected model
responders. Ollama used the copied model store, new HOME, cloud disabled, one
loaded model and bounded context. It bound only to 127.0.0.1:11434; the UI used
127.0.0.1:18017. Both ports were free beforehand, and only child process groups
started by this run were stopped afterward.

Preparation uses existing macOS tools and a host interpreter to inspect/extract
archives; this is not a zero-software host bootstrap. Application/package
execution used the extracted runtimes and reconstructed dependencies. macOS
system libraries/GPU drivers remain host supplied. Process isolation does not
mean the host Wi-Fi, other apps or OS services were disconnected.

The final successful run started with fresh catalog, UI state and HOME. Earlier
disposable attempts were retained under `previous-attempt-*`. Harness corrections
used the actual `/` route for the UI entrypoint, allowed normal closed-socket
TIME_WAIT during the port preflight, and used source-matching fixture query terms.
The app's existing strict FTS policy requires every query term in supporting text;
this smoke is not a new natural-language retrieval quality claim. macOS sandbox
requires `localhost:*` in its network filter, rather than a literal IP string;
the service bindings themselves remained 127.0.0.1.

See the [evidence directory](evidence/m7-offline-rehearsal/README.md) for input and
output hashes, exact command records, the initial Python failure, successful
build logs, runtime assertions and sandbox policies. The prepared tree was
`/private/tmp/offline-kit-m7-rehearsal.77oxxd`; it is temporary and not a
production install path. The saved evidence is the durable record.

## Regression and completion checks

- `python3 -m unittest discover -s tests -v`: **190 passed in 27.083s**.
- `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`:
  **passed**; read-only planning did not download content.
- M1 provisioning verification: **13/13 ready** after the metadata evidence
  update; no artifact checksum changed.
- `git diff --check`: **passed**.
- Independent runtime review identified the need to retain the sanitized launch
  command and start the final catalog/UI run empty; both are reflected in the
  saved evidence and successful final run.

The recovery fix is procedural: use hash-checked local wheels before the final
frozen sync, and use independent npm configuration files. Application source,
locked dependency versions and production artifacts did not need changes.
Step-1 uncommitted work remains on `codex/m7-m1-provisioning` alongside this
record. Nothing was committed, pushed or merged.

## Remaining M7 work

The disposable rebuild slice is complete. Full M7 remains open: compatible host
installer execution on the M1, disconnected target-hardware acceptance with
memory measurements, separate encrypted backup/restore, alternate user/mount
and physical remount checks, and release/security/license/rollback evidence.
CLT 27.2 is inventory-verified for the M1's 27.2 but cannot be installed on this
development Mac's 26.4.1. No host installer acceptance is inferred from these
component-level tests. Optional adapters/readers and the separate CI/test Python
dependency environment remain outside this baseline rebuild inventory.
