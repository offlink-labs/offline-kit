# M7 — Release hardening

**Current status (2026-11-14):** This is a historical slice record. Subsequent
[M1 acceptance](M7_M1_ACCEPTANCE.md) closed M7 for its recorded scope. See the
[private v1.3.0 baseline](PRIVATE_RELEASE_BASELINE.md) for final release notes
and the refreshed backup; earlier pending-gate statements below describe the
state at the time of this slice.

Date: 2026-11-13 (America/New_York). Private, unpublished candidate:
**v1.3.0-rc.1**. Scope: SPEC U05/U06/U07/U12/U13/U14 and the M7 CI,
security/license, release-note and rollback gates. The subsequent authorized
[hosted CI validation](M7_HOSTED_CI.md) pushed the branch and opened private PR #25.
No tag, merge, public release or repository-visibility change was performed.

## Plan

1. Review existing workflows and pin the full CI environment so web/PDF tests
   cannot disappear through optional-dependency skips.
2. Review local file, archive, provisioning and browser trust boundaries;
   reproduce and fix concrete failures in disposable fixtures.
3. Query public package-version advisories and publisher tool-security records;
   inspect exact license metadata and retain third-party notices.
4. Prepare private release notes and rehearse the pinned baseline/candidate/
   rollback path using only synthetic originals and private-state fixtures.
5. Save test, build, advisory, license and rollback evidence without private data.

The user selected AGPLv3 for original code and requested that the codebase stay
private. [LICENSE](../LICENSE) contains the official AGPLv3 text and README
specifies **AGPL-3.0-only**. GitHub repository metadata confirmed `private`;
no repository setting was changed. Third-party materials keep their own terms.

## CI and build

- Python tests now use a complete, SHA-256-pinned 17-package
  `requirements-ci.txt`, installed with `--require-hashes --only-binary=:all:`.
  The runner requires FastAPI, HTTPX, Uvicorn and pypdf before discovery and
  fails unexpected skips. Linux permits only explicitly named macOS-only tests.
- Ubuntu 24.04/macOS 15 jobs run the strict suite, shell syntax, read-only plans,
  offline release checks and a pinned rollback rehearsal. Actions are pinned to
  reviewed commit IDs; credentials are not persisted and permissions are read-only.
- The frontend job verifies and extracts the selected npm CLI directly, avoiding
  Node's older bundled npm. It installs from the frontend lock with lifecycle
  scripts disabled, then runs TypeScript/Vite and runtime-notice checks.
- `make ui-build` also checks exact PATH Node/npm versions before installation;
  mismatched host tools fail with an offline-rebuild hint instead of running an
  unreviewed toolchain. The tested direct staged-CLI procedure remains available.
- The separate advisory job sends public package coordinates to OSV and fails on
  incomplete lookups, new/applicable findings or stale applicability evidence.
- [Hosted Linux/macOS, frontend and advisory workflows passed](M7_HOSTED_CI.md)
  for corrected head `c8735f9` in private PR #25. A GNU Make compatibility failure
  found on Linux was fixed without weakening tests. Later revisions need their
  own green checks; final evidence-commit run links are recorded in the PR.

The new Node 22.23.5/npm 11.21.2 toolchain passed a disposable offline install and
build under OS network denial. All **10 UI output files** exactly matched the
existing staged bundle. The UI archive was not replaced. The original npm cache
was successfully reused; its original generation provenance is retained.

## Security fixes

1. Indexing previously followed a top-level content directory symlink and could
   index outside files. Source-group symlinks/non-directory roots now fail before
   catalog mutation.
2. Symlinked index/catalog/state paths could redirect writes outside the workspace.
   Catalog, journal and state paths now reject links/foreign filesystems;
   catalog search/verification/stats use read-only SQLite connections.
3. UI packaging opened its destination before collecting required notices, so a
   missing license could truncate an existing archive. Packaging now validates
   notices first and publishes a closed/fsynced temporary archive atomically.
4. Staged FIFO artifacts could block before the regular-file check. Provisioning
   and Ollama setup now open staged files nonblocking and promptly reject FIFOs.

Focused review also covered bootstrap/eject ownership, storage/backup guards,
Python packaging, web jobs/file access/CSRF/loopback checks, no-store responses,
UI-memory persistence and frontend storage use. Current-tree private-path and
high-confidence credential-pattern checks are repeatable in `check_release.py`.
This is a scoped release review, not a full-history secret scan or exhaustive
security audit. Periodic pathname checks do not eliminate every same-user race.

## Dependency and tool results

- **pypdf:** the prior 5.9.0 adapter matched 115 OSV advisory IDs (including
  overlapping aliases, not 115 independently confirmed application exploits).
  The selected 7.1.0 wheel matches its exact PyPI SHA-256 and returned no matches.
  Sixteen index/PDF tests passed in isolation. The SSD-local adapter is updated;
  the prior directory is retained outside the active import path. Host Python
  packages and working project environments were not replaced.
- **Node:** 22.12.0 predates published October/November 2026 security fixes.
  The selected 22.23.5 arm64 archive matches the publisher's checksum list.
- **npm:** 11.6.2 included vulnerable archive-extraction dependencies. The selected
  11.21.2 archive matches its publisher SHA-512 and local SHA-256. Its 144 bundled
  package/version records are included in the audit/license inventory. Checked
  npm 10 alternatives contained more affected package versions.
- **Other host tools:** publisher reviews for staged uv, Ollama and Python are
  saved separately. No additional concrete version-specific blocker was established
  in that review; native libraries and all vendor binaries were not comprehensively
  audited. An empty publisher advisory page is not proof of absence.

### Two retained npm advisory matches

`glob 13.0.6` / `GHSA-3g3m-2fjr-6pw4` and `minimatch 10.2.5` /
`GHSA-g3hv-75wg-m249` remain in npm's publisher bundle. They are not silently
suppressed or described as patched. Static call-path review and instrumented
`npm ci --ignore-scripts --offline --no-audit --no-fund` / `npm run build` found
no calls to the affected glob/minimatch APIs. A separate run with an empty cache
validated CI's exact online `npm ci --ignore-scripts --no-audit --no-fund` and
`npm run build` commands with the same result. Positive-control probes confirmed
that the instrumentation detects those APIs. These packages are exclusive to
the npm build-tool inventory, not the browser runtime.

The applicability policy expires **2026-12-13** and binds the reviewed frontend
inputs, Node version, CI build workflow, npm preparation helper, exact npm archive
and reachability proof. New workspaces, scripts, tool versions, input changes,
new advisory IDs or incomplete checks fail closed. Raw advisory mode still reports
both matches and returns failure; reviewed mode retains them as
`reviewed_unreachable` for this exact baseline only. Generic npm commands, other
projects and future builds are outside that determination.

## License and distribution checks

The inventory records **230 scoped dependency entries** plus three OFL font
notices. Frontend/CI metadata drift, missing notices, unpinned actions and private
source paths fail the offline guard. Python licenses were checked against exact
PyPI versions; npm tool declarations come from its verified publisher archive.
Full UI runtime license texts and font notices remain in the packaged assets.

[THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) distinguishes original code,
UI runtime, build tools, Python, model terms and downloaded library content.
This is license/notice inventory validation, not a legal opinion or blanket
redistribution clearance for installers/models/content. No private projects,
chat text, credentials or personal backup manifests enter the evidence.

## Rollback

The [rollback procedure](RELEASE_ROLLBACK.md) and reproducible harness validated
merged M6 commit `c142608bff2075ac9cd7c38c78dfa0ee272c924a` → candidate → the same
baseline. Each phase rebuilt/searched/verified two synthetic catalog sources.
Real in-process FastAPI calls preserved exact prior messages, citations and
settings; chat/history stayed `no-store`. Message counts progressed 2 → 4 → 6.
Original synthetic source/configuration/download metadata hashes stayed unchanged,
and corrupted code snapshots were rejected before execution.

This ran under macOS network denial using one compatible isolated Python 3.12.16
environment. It establishes code/data compatibility and catalog reconstruction,
not dependency/host-tool downgrades, deployment activation or physical recovery.
Final independent review also corrected ancestor-symlink and inline/scalar
permission detection in the release checker and aligned advisory proof with the
actual online CI command path. No real service was stopped. Older code can
reintroduce fixed vulnerabilities;
select an older revision only after reviewing the specific recovery need.

## Verification and evidence

**274 tests passed in 35.800 seconds with zero skips** using isolated Python
3.12.16 under macOS network denial. Shell syntax, read-only plans, release/license
guards and `git diff --check` passed. The final advisory lookup covered **217
unique package coordinates**: two retained tool matches, zero applicable blockers
under the bound review policy. Exact commands and source hashes are recorded in
[evidence](evidence/m7-release-hardening/README.md). The updated M1 provisioning
manifest verifies **13/13 artifacts** for macOS 27.2, without installing them.

## Milestone acceptance and release scope

- Final code review passed; retain green checks on the selected merge revision
  in [private PR #25](M7_HOSTED_CI.md). The user authorized completing the proposed
  merge steps on 2026-11-14; no tag or publication is included.
- [M1 functional acceptance](M7_M1_ACCEPTANCE.md) passed by user report: staged
  Python/frontend rebuild, disconnected runtime/privacy, actual second account,
  shutdown/restart and physical eject/remount recovery.
- The [measured M1 report](M7_M1_ACCEPTANCE.md) now closes hardware acceptance
  for the recorded synthetic workload. All five requests passed; pressure reached
  warning (not critical), and swap grew by 629.13 MiB. Those caveats are retained.
- M7 acceptance is complete. Implementation merged as `4ac1382` with passing CI;
  measurement tooling/evidence/status changes are tracked in PR #26.
  Preserve private visibility; tagging/publication is a separate action.

Raspberry Pi/server mode remains a future architecture: replace Mac binaries and
Python wheels with a Linux/architecture-specific inventory and define authenticated
LAN/privacy boundaries before exposing the loopback-only service. Nothing in this
candidate implements or validates that mode.
