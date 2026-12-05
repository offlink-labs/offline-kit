# Content ingestion security hardening

## Changes

- Encrypted, unsupported and malformed ZIPs produce per-file parse statuses;
  valid documents still commit in the same catalog refresh. Storage/database
  failures retain scan rollback semantics.
- ZIP/PDF parsing runs in a child process with CPU, wall-time, memory and
  extracted-text budgets. Extracted content stays in memory rather than host
  temporary files. Limits and macOS monitoring caveats are in CONTENT.md.
- Downloads and download-state publication use pinned no-follow directory
  descriptors. Directory swaps cannot redirect writes to another tree.
- Cached files are rehashed before KEEP/HTTP 304 success. Mismatches preserve
  source bytes, report ERROR and invalidate publisher-verification claims.
- Git operations validate all managed ancestors and filesystem identity before
  subprocesses; CLI mutations check the mounted workspace.

## Verification

Verified on macOS with Python 3.12.16 in a tracked-source-only copy at
`/private/tmp/offline-kit-security-2v52am01`. No application service, real content
indexing, library download, model operation or personal repository operation was
run. Only source/test/documentation changes were copied back after verification.
Existing unrelated working-tree changes were preserved.

The test process ran under a macOS sandbox denying file writes outside
`/private/tmp` (apart from `/dev/null`) and external networking. Loopback was
allowed for the local synthetic OAuth callback test. Python bytecode writes were
disabled. Missing test dependencies were copied from existing local caches into
the temporary test directory; the pypdf 7.1.0 wheel matched the CI-locked hash.
No dependencies were downloaded or installed into the user's environment.

Commands (all executed from the temporary source copy under that sandbox):

```sh
python scripts/run_ci_tests.py --report /private/tmp/offline-kit-security-result.json
python -m unittest discover -s tests -p 'test_index.py' -v
bash -n bootstrap.sh
make plan
make content-plan PROFILE=starter
```

Results: full suite **517 tests passed, zero failures/errors/skips**; final
parser subset **26 tests passed**; syntax and both planning commands exited 0.
Fourteen new regressions cover malformed/encrypted/unsupported archives, mixed
valid-file commits, real PDF worker behavior, time and memory termination,
extraction budgets, cached hash failures/304 behavior, destination swaps during
network and publication, and repository ancestor replacement. The existing
workspace-replacement regression was adapted to the descriptor-based helper.

An initial full-suite attempt exposed missing optional test dependencies, the
network sandbox blocking its loopback fixture, and an outdated mocked helper.
Those were corrected before the successful complete run.

## Limits

The macOS memory monitor samples resident usage, so brief overshoot is possible.
The parser worker is resource isolation, not a privilege/filesystem sandbox.
Git ancestor checks do not eliminate all same-user rename races inside Git.
Linux resource-limit behavior was implemented but not exercised on this Mac.
No live-source downloads or target-M1 performance measurements were performed.

## Post-merge regression verification

Verified merged commit `2916b6d5a26cdad223981d910e4a69b9cd1ef3d1` in a fresh
tracked-source archive under `/private/tmp/offline-kit-postmerge-_hy5ofvt`. The
macOS sandbox restricted writes to that temporary directory and `/dev/null`,
blocked external networking, and allowed loopback for synthetic local fixtures.
No source checkout or existing data was written during verification.

- `python scripts/run_ci_tests.py --report ...`: **517 tests passed**, zero
  failures, errors, or skips (macOS, Python 3.12.16).
- All **14 security regressions passed**, including malformed/encrypted ZIP
  isolation, parser time and memory limits, cache hash verification, download
  directory swaps, and Git ancestor symlinks.
- Shell syntax checks, `make plan`, and `make content-plan PROFILE=starter`:
  passed.
- All 11 security files in the local checkout matched the merged commit.

The unrelated working tree was not written by the test run. Two unrelated M8
files changed concurrently during verification and were left untouched.
Full machine-readable results: `/private/tmp/offline-kit-postmerge-_hy5ofvt/verification.json`.
