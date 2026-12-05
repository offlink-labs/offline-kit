# BR-02 focused release validation — 2026-11-18

## Evidence boundary for the PR #42 follow-up

This note records the earlier `codex/br02-accessibility-review` branch, ending
at `c43e5c1`. Its 484-test result and dependency installation are historical;
they are not results for the focused `codex/br02-pr42-validation` branch.
The focused follow-up starts at PR #42 head `f133981` and retains that base's
CI requirements (including its existing `httpx2` pin). Fresh results for the
follow-up are recorded in [the hosted validation note](pr42-validation-2026-11-18.md).

## Scope

Validated a dedicated managed worktree based on the BR-02 commit `002cdae`.
The worktree contains one accessibility adjustment in
`frontend/src/style.css`: the sidebar column now uses `12.5rem` so it scales
with the selected text size. This fixes navigation labels wrapping at 200%
text. The shared checkout contained MAP-02 work; it was left untouched. During
this review the shared checkout advanced to `6247c3b`, which is not included in
this BR-02 worktree. No product data changed during validation.

## Build results

The repository pins Node `22.23.5` in `frontend/.node-version`. I downloaded
the official [Node.js v22.23.5 Apple Silicon archive](https://nodejs.org/en/download/archive/v22.23.5)
to `/private/tmp`, checked it against the official SHA-256 manifest, then
extracted it there without a system install. Archive SHA-256:
`e7131995759b61a0170b646010d2ad35a5d37b4cb0d471f3e8317eac6f742f3d`.
The tested runtime reported Node `v22.23.5` and npm `10.9.9`.

| Command | Result |
| --- | --- |
| `PATH=/private/tmp/offline-kit-node-v22.23.5/runtime/bin:$PATH npm run build` | Passed: TypeScript check and production Vite build on pinned Node 22.23.5. |
| `PATH=/private/tmp/offline-kit-node-v22.23.5/runtime/bin:$PATH ./node_modules/.bin/vite build --mode screen-review --base=./` | Passed: isolated screen-review Vite build on pinned Node 22.23.5. |

Both builds emitted the existing Maps chunk-size warning (about 1.12 MB
minified) and the review build also emitted a Vite `inlineDynamicImports`
deprecation warning. Node was extracted into `/private/tmp`; it was not
installed system-wide.

The scripted browser suite was rerun with Playwright `1.64.1` (installed from
the npm registry only under `/private/tmp` with
`npm install --prefix /private/tmp/br02-playwright --ignore-scripts --no-save playwright@1.64.1`)
and cached Chromium `156.0.8078.4`:

```sh
env BR01_PLAYWRIGHT=/private/tmp/br02-playwright/node_modules/playwright \
  /private/tmp/offline-kit-node-v22.23.5/runtime/bin/node \
  tests/ui/check_screen_review.cjs /private/tmp/br02-evidence
```

Result: **24 layout cases passed** across theme, text size, and viewport
combinations. Home/Search/Library navigation, filtering, details and preview,
empty/unavailable recovery, keyboard focus, app-needed gating, unknown
provenance, forced colors, reduced motion, and embedded Maps theme rendering
passed. The report has `errors: []` and `external: []`; see
[machine results](release-validation-browser-checks.json). The fixture is
synthetic and disables file actions. At 200% text, all sidebar labels now stay
on one line.

The review dependency and Node runtime were temporary; no project package or
lockfile changed. The suite blocks external page requests. The local test
server used loopback only.

## Approved target device

On 2026-11-18 the product owner selected the current MacBook Air with Apple
M5 and 24 GB RAM as the target for this desktop UI update. This supersedes the
M1 hardware prerequisite for this BR-02 slice only; historical M1 results and
other product milestones retain their recorded scope. The builds, 24 browser
cases, and desktop visual checks above were performed on this M5. No hardware
substitution remains pending for this slice. VoiceOver was confirmed Off in
System Settings after the target change.

## Checks not completed

### VoiceOver follow-up attempt on M5

On 2026-11-18, opened the built synthetic screen-review fixture in native
Safari at `http://127.0.0.1:8766/screen-review.html`, enabled VoiceOver through
System Settings, and focused the Home search input. Safari exposed the label
`Search your local catalog` and the expected Home navigation/content controls.
The VoiceOver process was confirmed running. However, attempts to inspect its
window by application name, bundle identifier, and application path timed out;
Safari window screenshots did not include the caption panel. VoiceOver
navigation and copy-last-spoken-phrase shortcuts did not yield observable
announcement output through the UI tool. No speech transcript was captured,
and this attempt does not count as a spoken-announcement pass or a UI defect.

VoiceOver was switched off and its Settings switch was observed as `off`.
The temporary Safari review tab was closed and the loopback server stopped.
Manual listening or a working VoiceOver caption capture is still required.

- Spoken VoiceOver announcements have not been verified. Accessibility-tree
  inspection and keyboard tests passed for their recorded scope, but do not
  establish what the screen reader announces. This remaining check applies
  to the approved M5 target; no M1 review is required for this UI slice.
- The screen-review Maps fixture has no regional tile package; live Maps
  appearance remains outside this validation.

## Additional regression and release checks

After the product owner deferred VoiceOver on 2026-11-18, the independent
checks below completed on the M5 without application-code changes.

| Command | Observed result |
| --- | --- |
| `bash -n bootstrap.sh` | Passed. |
| `make plan` | Passed; read-only plan. |
| `make content-plan PROFILE=starter` | Passed; starter transfer estimate 60 MB, configured maximum 90 MB; no download performed. |
| `/private/tmp/br-review-py/bin/python -m unittest discover -s tests -v` | 484 tests passed in 33.136 seconds, zero errors, failures or skips. Temporary fake-drive and loopback HTTP fixtures. |
| `python3 scripts/check_product_contracts.py --tsc /Volumes/OFFLINE-KIT/offline-kit-main/frontend/node_modules/typescript/bin/tsc` | Passed: 72 shared Python/TypeScript conformance vectors; golden results and snapshot tokens agree. Used existing compiler read-only and Node 24.22.2; separate from the pinned Node 22 build evidence above. |
| `/private/tmp/br-review-py/bin/python scripts/check_release.py --root .` | Passed: 641 source files, 259 dependency records and 3 font notices checked; `issues: []`. This is the tool's current-tree credential-pattern and license-metadata check, not full Git history or legal review. |

The successful regression run reused an existing temporary Python 3.12.16
environment containing FastAPI 0.136.3, Starlette 1.10.0, HTTPX 0.28.1,
httpx2 2.16.0 and pypdf 7.1.0. No packages were installed during this follow-up.
Because `httpx2` is present in that environment but absent from the checked-in
CI requirements, this result does not establish clean dependency-install
reproducibility. The earlier missing-TestClient dependency limitation is
resolved for this local run only.

The initial default `python3` attempt used Python 3.15.2 and reported six
loopback-bind permission errors and 49 missing-optional-dependency skips.
Rerunning with the existing Python 3.12 environment and permitted loopback
fixtures resolved all of those results. The initial `make product-contract-check`
could not find the removed local `node_modules`; the explicit existing compiler
path above resolved it without installing dependencies or changing the checkout.

VoiceOver remains explicitly deferred by the product owner, not passed.
No deployment, push, merge, runtime-setting change or content download occurred.

## Clean CI dependency installation — 2026-11-18

A new `/private/tmp/br02-clean-ci-20261118` Python 3.12.16 virtual environment
was created with `include-system-site-packages = false`. It inherited no
packages from the earlier review environment. Installed only the checked-in
hash-locked requirements using the same command as CI:

```sh
/private/tmp/br-review-py/bin/python -m venv /private/tmp/br02-clean-ci-20261118
/private/tmp/br02-clean-ci-20261118/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements-ci.txt
/private/tmp/br02-clean-ci-20261118/bin/python -m pip check
/private/tmp/br02-clean-ci-20261118/bin/python scripts/run_ci_tests.py --check-only
/private/tmp/br02-clean-ci-20261118/bin/python scripts/run_ci_tests.py --report /private/tmp/br02-clean-ci-report.json
/private/tmp/br02-clean-ci-20261118/bin/python scripts/check_release.py --root .
/private/tmp/br02-clean-ci-20261118/bin/python scripts/validate_release_rollback.py --baseline c142608 --report /private/tmp/br02-clean-ci-rollback.json
bash -n bootstrap.sh scripts/eject_offline.sh scripts/serve_ui_offline.sh scripts/ssd_mount.sh
make plan
make content-plan PROFILE=starter PYTHON=/private/tmp/br02-clean-ci-20261118/bin/python
```

All commands passed. Installation verified the pinned wheel hashes; `pip check`
reported no broken requirements. The strict CI runner passed **484 tests with
zero failures, errors or skips**. See [clean-environment test report](clean-ci-tests-2026-11-18.json).
The release check reported 641 source files, 259 dependency records, 3 font
notices and no issues. The synthetic baseline → candidate → rollback rehearsal
passed, preserving source/configuration metadata and private UI history while
Python network connections were denied. Shell syntax and both plans passed.

**Correction to the earlier dependency concern:** `httpx2` was absent in this
clean environment. Installed Starlette 1.10.0 explicitly falls back to HTTPX
0.28.1 and emits a deprecation warning. It does not require `httpx2` for the
current pinned tests. No dependency or lockfile change is needed; adding a new
HTTP client would unnecessarily expand this fix. Migration before a future
Starlette version removes the fallback remains a maintenance consideration.
Both Python dependency-install workflows now run `python -m pip check`
immediately after installation to reject dependency conflicts explicitly.

This establishes clean installation and local CI-command execution on the M5,
not a hosted Ubuntu/macOS matrix pass. Package-registry access was limited to
the requested dependency installation; packages were installed in `/private/tmp`,
not the system or operational SSD environment. VoiceOver stayed deferred and
was not enabled. No push, deployment or runtime-setting change occurred.

## Release status

Focused isolation, pinned-runtime builds, and the scripted fixture suite are
complete on the approved M5 target. BR-02 release acceptance remains open until
spoken VoiceOver behavior is verified on that device. BR-03
artwork closeout and phone adoption remain separate tracks.
