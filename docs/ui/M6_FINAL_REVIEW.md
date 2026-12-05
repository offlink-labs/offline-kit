# Final M6 code review — 2026-11-13

**Verdict:** No remaining blocking findings identified in the reviewed scope.
Implementation and acceptance validation are complete; final code review and
checks passed. Changes still require commit and PR/merge. No commit, push or
merge was performed as part of this review.

## Scope

Reviewed the M6 branch changes relative to the local `origin/main` reference
`45ca22d`, branch HEAD `13911c3`, and the outstanding working-tree changes.
This is a local code review, not a new remote CI or independent human approval.
The review covered the six-tab browser/API behavior, runtime preferences and
privacy boundaries, staged Ollama installation, launcher/ejection orchestration,
recovery fixtures, tests and acceptance records. Existing eject-script changes
were preserved and their fixture tests included in validation.

## Findings fixed

| Finding | Fix | Regression evidence |
| --- | --- | --- |
| P2: Malformed `config/ai.json` could crash `/api/runtime` and health instead of exposing recoverable model-unavailable state. `{"rag": []}` reproduced an uncaught `AttributeError`; non-string model values could also reach the UI. | Validate the RAG object and configured model name before using them. Preserve access to Settings and the ability to select an installed model. | `tests.test_web_runtime` covers null/list/string RAG values and invalid model types/names; readiness remains available and saving a valid model preference recovers. |
| P2: `bootstrap.sh stop` removed the tracked PID and reported success immediately after signaling Ollama, even if the process remained alive. A retry then lost the service record and ejection could proceed to cleanup before shutdown completed. | Wait up to 15 seconds for exit. If still alive, fail and retain the PID for retry; the eject script then stops before helper cleanup/ejection. No force-kill added. | `tests.test_ollama_shutdown` verifies graceful waiting, one signal, PID removal only after exit, and timeout/PID preservation. Ejection tests cover stop failure preventing cleanup/ejection. |
| P2: PR CI exposed a macOS-only `/private/tmp` path in the Makefile eject target, preventing the fake-ejection tests from running on Linux. | Use `/tmp`, available on both macOS and Linux, before invoking the staged eject script. | Existing Makefile-target tests exercise both eject aliases with mocked signals and diskutil; no real ejection. |

Browser runners now accept `OFFLINE_KIT_UI_EVIDENCE_DIR` so regression runs can
write fresh evidence without replacing the user's approved screenshot set.
The recovery runner's generated limitation text refers to separately recorded
M1 results instead of incorrectly calling them pending.

## Verification

Development Mac: macOS 26.4.1. All services and browser jobs below used disposable
fixtures; no production Ollama service was stopped and no physical SSD was
ejected. No app/model/content download or installation was performed.

| Check | Observed result |
| --- | --- |
| `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_web_runtime tests.test_ollama_shutdown tests.test_eject_offline -q` | 20 passed in 9.090 seconds |
| `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v` | **181 passed in 25.499 seconds** |
| `npm_config_offline=true npm run build --prefix frontend` | TypeScript and Vite production build passed using installed dependencies |
| `python3 tests/ui/check_home_browser.py` against `home_fixture.py` on 8018 | Passed; [report](evidence/m6-final-review/home-browser-checks.json) |
| `python3 tests/ui/check_catalog_browser.py` against `catalog_fixture.py` on 8019 | Passed; [report](evidence/m6-final-review/catalog-browser-checks.json) |
| `python3 tests/ui/check_all_tabs_browser.py` against `all_tabs_fixture.py` on 8020 | Passed; [report](evidence/m6-final-review/all-tabs-browser-checks.json) |
| `python3 tests/ui/check_recovery_browser.py` (starts its own fixture on 8022) | Passed; [report](evidence/m6-final-review/recovery-browser-checks.json) |
| `bash -n bootstrap.sh scripts/serve_ui_offline.sh scripts/eject_offline.sh` | Passed |
| `make plan`, `make content-plan PROFILE=starter`, `make lint`, `git diff --check` | Passed; planning remained read-only |

Browser suites used the production build and temporary evidence directories.
They cover responsive views, preferences, memory deletion/session mode, cited
fixture Chat, confirmed/canceled app handoffs, job failure/cancellation/retry,
privacy and missing-state restoration. The catalog suite intercepts its explicit
Google handoff; it does not navigate to Google. Fixture servers were stopped
after the checks. Existing dependency deprecation/resource warnings remain.

The staged UI archive matches all 10 files in the rebuilt `frontend/dist`,
including four bundled font files. Runtime notices are present, and the archive
hash matches the provisioning manifest: **419,498 bytes**, SHA-256
`948f08413e27de5138c1709449a85ba9d3c9b3652a46a6b3f91d5b888bbe5916`.
No static bundle replacement was necessary.

## Acceptance and limits

The user's [M1 acceptance results](../TARGET_M1_ACCEPTANCE.md#final-m6-disposable-recovery-results--2026-11-13)
remain the evidence for native Safari/accessibility, offline cited Chat and
the manual recovery scenarios. The two review fixes above have automated
regression evidence on the development Mac, not a new M1 run.

Physical remount/replacement-disk recovery, clean-Mac provisioning, memory
pressure, backup/restore and release validation remain separate M7 work.
This review does not authorize or perform merge, or mark M7 checks complete.
