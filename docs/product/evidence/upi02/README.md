# UPI-02 local foundation evidence

Baseline: merged PR #31 `613b92b8148074694f80847fc5f710db4f79afd6`, including then-merged M8 changes. Final validation: 2026-11-15 UTC.
This is shared/desktop foundation evidence; the full UPI-02 gate still requires
the future MOB-02 production consumer after MOB-01 feasibility. It does not mark
whole cross-platform parity rows passed. See [scope and paired design](../../UPI_02.md).

Environment: disposable source copy at `/private/tmp/offline-kit-upi02-validation`,
fake SSD content, Python 3.13.7, Node 25.2.1, Chromium 151.0.7922.34. Existing
frontend/PDF/browser dependencies were reused; none were installed/downloaded.

| Exact command | Result |
| --- | --- |
| `PYTHONPATH=/private/tmp/upi01-python-deps python3 -m unittest discover -s tests -v` | 400 passed on the merged baseline; zero failures/errors/skips. |
| `PYTHONPATH=/private/tmp/upi01-python-deps python3 scripts/run_ci_tests.py --report /private/tmp/upi02-merged-ci-report.json` | 400 passed, zero errors/failures/skips; [report](python-tests.json) |
| `python3 scripts/check_ui_foundations.py` | 47 preference/state/contrast/license assertions passed |
| `python3 scripts/check_product_contracts.py` | 72 Python/TypeScript vectors passed |
| `node node_modules/typescript/bin/tsc --noEmit` (frontend) | Passed; includes shared components and review entry |
| `node node_modules/vite/bin/vite.js build` (frontend) | Passed; production desktop output |
| `node node_modules/vite/bin/vite.js build --mode review` (frontend) | Passed; separate synthetic paired review output |
| `python3 tests/ui/check_foundations_browser.py --output /private/tmp/upi02-merged-browser-evidence` | 9 acceptance groups passed; [report](browser-checks.json) |
| `python3 tests/ui/check_all_tabs_browser.py` against disposable `all_tabs_fixture.py` | Passed; [report](desktop-regressions.json) |
| `python3 tests/ui/check_catalog_browser.py` against disposable `catalog_fixture.py` | Passed; [report](catalog-regressions.json) |
| `bash -n bootstrap.sh` | Passed |
| `make plan` | Passed; read-only fake-workspace plan |
| `make content-plan PROFILE=starter` | Passed; read-only starter plan |
| `python3 scripts/check_release.py --root . --installed-frontend` | Passed; 231 dependency records; no issues |
| `python3 scripts/package_ui_bundle.py` | Passed; 427,658-byte archive; hash in [validation record](validation.json) |
| `python3 scripts/audit_dependencies.py --root . --online --policy config/dependency-advisory-review.json --output /private/tmp/upi02-merged-advisories.json` | Exit 0; 217 public coordinates; two retained reviewed tool matches; zero blocking matches |
| `git diff --check` | Passed |

The archive was inspected: it contains `ui/index.html`, runtime/font notices and
the copied Unicode license, with no review HTML or fixture UI in its JavaScript.
The final desktop rebuild also ran `node frontend/node_modules/typescript/bin/tsc --noEmit -p frontend && node frontend/node_modules/vite/bin/vite.js build frontend` from the sandbox root after the readiness refinement.
Builds and the archive stay in the disposable workspace; this does not replace
staged artifacts on the user's SSD. The validation record pins tested source
and asset hashes.

Browser tests block external requests and reported zero attempts and zero JS
errors. Browser checks exercise populated screens, source/retry context,
cancellation focus, deletion failure, denied browser
storage, and the four-field presentation allowlist. Text reflow covers 320–1440
px at 100/150/200%; existing desktop checks also cover 2× CSS zoom. This is not
manual browser zoom, VoiceOver, physical iPhone/Android, real file-grant or
disconnected-device evidence. No actual copies/readers/state transfer are
implemented by the paired review.

During development the checks exposed dialog reverse-Tab behavior, ambiguous
preference labels and long-word overflow at 200% text. These were corrected and
the final checks passed. Earlier checks on the pre-merge baseline hit the
previously documented maps JSON-capture issue; focused/strict reruns passed.
Final validation on the merged baseline passed both the ordinary and strict
400-test suites. Shared unit/contract checks cover byte-versus-record semantics.

## Screenshots

Populated desktop library

Paired synthetic states

Narrow paired fixture in dark mode
