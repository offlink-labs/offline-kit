# Local diagnostics and support report implementation

Integrated on `feat/alpha6-diagnostics`, based on PR #22 commit `da841c6`.
Preserves the Builder, weekday Chat and reversible upgrade changes. Historical
PR #23 evidence stays tied to its original builds; no hardware approval transfers.

## Delivered behavior

- Settings → Diagnostics & support stores local backend startup/shutdown and
  browser indexing outcomes as predefined codes, times and optional duration.
- Create support report collects an allowlisted health snapshot. The full JSON
  preview can exclude recent events; Export report saves the exact displayed
  text. Discard and ten-minute expiry remove the preview from component memory.
- Clear diagnostics requires confirmation and preserves other application data.
- The store is independent of conversations, bounded to 2,000 events and 512 KiB
  per current/replacement file, and follows the global retention setting.
- Diagnostic writes are best-effort and fail closed on unsafe paths, replacement
  workspaces, corrupt records, busy storage and I/O failures. No raw exception
  text, custom model names, paths, content or credentials enter reports.
- Index jobs publish terminal status only after their final local writes finish,
  preventing a report/next operation from racing diagnostic finalization.
- Workspace replacement invalidates previews and blocks stale exports and clear
  confirmations, including replacement while acquiring the local session token.
- No remote transport, upload endpoint, background service or new dependency.

The UI follows the current `VISUAL_DESIGN_SYSTEM.md` and `COMPONENT_SPEC.md`:
shared graphite/lime signature buttons, neutral supporting panel, semantic danger
action, bundled Poppins/Lexend/JetBrains Mono, theme tokens and responsive reflow.
It does not change navigation, assets, model settings or existing theme contracts.

## Validation

All application tests use disposable synthetic workspaces.

| Check | Result |
| --- | --- |
| `/private/tmp/offline-kit-17/venv/bin/python -B -m unittest discover -s tests -p test_diagnostics.py` | 7 passed: allowlist/tampering, retention/count/byte caps, unsafe links, replacement workspace, concurrency, atomic failure preservation |
| `/private/tmp/offline-kit-17/venv/bin/python -B -m unittest discover -s tests -p test_support_report.py` | 6 passed: projection, authentication/origin/CSRF, partial report, retention/deletion, storage failure, completed indexing event |
| `/private/tmp/offline-kit-17/venv/bin/python -B -m unittest discover -s tests -p test_web_jobs.py` | 8 passed |
| `PYTHONWARNINGS=ignore python3 -B -m unittest discover -s tests -v` with the provisioned web interpreter | 1,568 tests passed on the combined candidate, including upgrade/rollback diagnostic-module coverage |
| `scripts/build_ui.py` with pinned Node 22.23.5/npm 11.21.2, fresh online cache and subsequent offline replay | Both passed, including TypeScript, production bundle, exact-artifact Picomatch controls and npm reachability checks; online review and screen-review modes passed |
| `scripts/audit_dependencies.py --online` with both build records and current policy | Zero applicable advisory matches and zero blocking matches |
| `python3 -B tests/ui/check_diagnostics_browser.py` against a fresh `catalog_fixture.py` server | Passed: exact export equality, event inclusion, discard/expiry, clear/cancel, unavailable/retry, workspace replacement, keyboard focus, three themes and narrow 200% text reflow; zero external requests and page errors |
| `scripts/check_product_contracts.py`; `scripts/check_ui_foundations.py` | 72 conformance vectors and 47 shared UI assertions passed |
| `scripts/check_release.py --installed-frontend` | Source credential patterns, recorded licenses and runtime notices passed |
| `scripts/validate_release_rollback.py --baseline da841c6a5b989f1674b0dceeeb521d8defb286d6` | Synthetic rollback to PR #22's prior source passed |
| `bash -n bootstrap.sh`; `make plan`; `make content-plan PROFILE=starter`; `git diff --check` | Passed |

The expired review on the original feature base was resolved by carrying the
feature onto the current release branch's reviewed policy, valid through
2026-12-24. No mitigation hash, restriction or expiry was bypassed. The initial
offline replay found incomplete cached package archives; explicitly caching
the locked nonoptional and host-native archives enabled the successful offline
replay without dependency changes. Native deployment is not claimed.

Browser screenshots and structured results are generated under
`/tmp/offline-kit-diagnostics-evidence/`. Run the browser check against a **fresh**
fixture server because its final clear test intentionally removes startup events.

## Remaining boundaries

This slice does not provide a native startup-failure report, standalone CLI
exporter, RAM/build identification, or additional event producers. Build metadata
is explicitly `not_recorded`. Native save-dialog/Safari and physical-device
validation are still unverified; Chromium download behavior is tested. Existing
raw CLI/Ollama logs remain outside this feature's collection and deletion scope.
The store is a best-effort diagnostic aid, not an audit trail. No claim of
forensic erasure or anonymous data is made.

Release acceptance remains gated on fresh hosted CI, physical-device and
independent first-use evidence, and explicit approval of the artifact review.
The current build reviews must still be valid at distribution time.
