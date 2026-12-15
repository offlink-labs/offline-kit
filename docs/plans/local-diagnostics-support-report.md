# Offline Kit: local diagnostics and support reports

Status: proposed implementation plan; no application changes made.

## Scope and inspection basis

Inspected the local source checkout at commit `33fe886` (clean working tree), rather than the older staged copies on the SSD. This was a static source review, not a runtime audit. No GitHub access, application launch, private log reading, or user-content inspection was needed.

Goal: retain bounded, useful operational diagnostics locally and let the user preview and explicitly export a support report. No analytics, upload endpoint, background transmission, installation identifier, or reconnect queue.

## What exists

| Existing piece | Evidence in source | Reuse or gap |
| --- | --- | --- |
| Settings diagnostics | `frontend/src/Settings.tsx` loads `/api/runtime` and displays storage, catalog and model-service state | Extend the existing Settings surface with a dedicated support-report flow |
| Health checks | `src/offline_kit/web.py`, `/api/health` | Reuse bounded checks for mount identity, storage and catalog health |
| Runtime details | `src/offline_kit/web.py`, `/api/runtime` and `model_state()` | Do not export the response wholesale: it includes application paths and model names |
| Packaged capability boundary | `src/offline_kit/runtime_context.py`, `packaged_route_allowed()`; packaged `model_state()` returns unavailable placeholders | Add narrow report routes; distinguish disabled capabilities from failures |
| CLI diagnostics | `bootstrap.sh` `status`/`doctor`; `Makefile` `doctor` | Preserve compatibility. Raw output includes paths and is not a suitable support-report payload |
| Privacy and retention rules | `docs/UI_PRIVACY_AND_RETENTION.md` | Operational records should contain only timestamp, component and safe codes; follow global retention (90 days default). Delete memory preserves operational logs |
| Retention implementation | `src/offline_kit/ui_memory.py`, `_cleanup()` | Reviewed cleanup covers memory records, but no general operational-log rotation was found there |
| Restricted server logging | `src/offline_kit/cli_server.py`, `src/offline_kit/launcher_server.py` | Access logging is disabled; packaged launch disables ordinary Python logging. Preserve these restrictions |
| Legacy service logs | `bootstrap.sh` redirects Ollama output into `logs/ollama.log` | Exclude raw logs from reports; do not treat them as safe structured diagnostics |
| Component measurements | `frontend/src/mapPerformance.ts` retains at most 40 scalar samples in memory | Useful precedent for bounds; defer map integration from the first slice |
| Manual support guidance | `docs/troubleshooting.md` | Already asks for version/hardware and redacted errors, and excludes private prompts, paths and databases |

No general user-facing support-report preview/export flow or shared bounded diagnostic event store was found in the inspected source.

## Proposed user experience

Settings → Diagnostics & support:

1. Show current local health and a short explanation: “Diagnostics stay on this device. Nothing is sent automatically.”
2. **Create support report** builds a fixed snapshot. Checks are read-only, bounded, and do not install, start services, scan content, or repair anything.
3. Show a readable preview of every included field and event, grouped into system, component health and recent diagnostics. Let the user exclude the recent-events section.
4. **Export report** saves the exact previewed snapshot as a readable UTF-8 JSON file. No hidden attachments or additional collection during export. Native and browser downloads must both be verified.
5. **Clear diagnostics** uses a separate confirmation and deletes only diagnostic records. Explain that previously exported copies remain wherever the user saved them.

Keep previews in memory, expire/discard them on close or session end, and apply `Cache-Control: no-store`. Do not persist them in browser storage. Preview formatting may be friendly, but every exported field must be visible. A size-limited JSON file keeps the first release simpler to inspect than a ZIP archive.

## Data contract

Use a versioned allowlist, not a sanitizer that attempts to clean arbitrary logs after collection.

- Report metadata: schema version, report creation time, application release/build identifier, packaged/development mode.
- System: macOS version, architecture, RAM capacity; no hostname, account name, serial number or hardware identifier.
- Workspace: connected/unavailable state and rounded storage capacity/free space; no mount path, volume label, UUID or workspace identity token.
- Components: enabled/disabled/available/unavailable/unknown status; bounded catalog schema/readiness checks; local model service state only where that feature is enabled.
- Events: UTC timestamp, predefined component/event/error codes, severity, bounded duration and numeric counts where needed. No arbitrary string metadata.
- Missing data: explicit unavailable/timeout/unsupported status rather than raw exception text. Partial reports should remain useful.

Exclude prompts, answers, searches, titles, filenames, paths, repository URLs, source excerpts, locations, listening/reading history, credentials, request headers, environment variables, raw stack traces, configuration dumps and database copies. Exclude custom model names from v1; model availability is sufficient initially. Accept only validated release identifiers, never build-machine paths or author metadata.

Initial event coverage: backend startup/shutdown, workspace loss, catalog readiness failure, index job outcome and elapsed time, and supported local-service probe failures. Record operation outcomes, not navigation or feature-use analytics. Prevent repeated probe failures from flooding the store.

## Storage and failure behavior

Add a dedicated diagnostic store under validated `runtime/ui/`, independent of conversation content. Proposed starting limits: 5 MiB total storage budget, at most 2,000 events, and the existing global retention period, whichever removes data first. Include journal/sidecar behavior in the disk budget; cap serialized event size before writing. Enforce expiry on startup, retention changes, writes and reads, including long-running sessions.

Keep diagnostic writes bounded and best-effort: unavailable/full/read-only storage must not prevent normal work or recursively produce more diagnostic events. Reuse workspace identity and symlink protections. After drive removal, do not write into a replacement directory or silently fall back to host disk.

For startup failures before a validated workspace exists, retain only a bounded in-memory diagnostic summary. Provide the same preview/export through the native failure surface or a local CLI fallback; do not introduce persistent host logging. Confirm the native launcher implementation and save behavior during implementation before choosing its integration hook.

Export only on explicit action. A browser download can save outside the SSD through the browser's normal download behavior; this is an intentional user-owned copy, outside application retention. Do not accept an unrestricted server-side destination path from a web request.

## Implementation sequence

1. **Define the contract and shared collector.** Add `src/offline_kit/diagnostics.py`, a versioned report/event schema and focused tests. Extract safe health values from existing checks without copying raw responses. Reconcile the privacy contract's “no telemetry” language with local diagnostics and explicit exports. Audit producer logging separately; never make raw logs report inputs.
2. **Add bounded retention and initial events.** Add a diagnostic store module; connect it to workspace guards and `ui_memory.py` retention changes. Instrument selected startup/index outcomes. Preserve disabled access logging and packaged logging restrictions. Add scoped clear-diagnostics behavior without changing Delete memory semantics.
3. **Build preview and export.** Add narrowly authorized local routes in `web.py` and `runtime_context.py`, with existing authentication/origin/CSRF rules where applicable. Extend `Settings.tsx` and `settings.css`; use an immutable in-memory snapshot so new events cannot silently change the export after review. Add a bounded preview lifetime and size limit (proposed 1 MiB), showing any truncation explicitly.
4. **Cover failure paths and ship guidance.** Add a CLI report command using the same collector and serializer; default to preview, with explicit export. Integrate native startup-failure reporting after checking the launcher boundary. Update `docs/privacy.md`, `docs/UI_PRIVACY_AND_RETENTION.md` and `docs/troubleshooting.md` with exact inclusion, retention and sharing behavior.

The first usable delivery should include snapshot preview/export even if only a few event producers are instrumented. Broader component coverage can follow without changing the data-sharing promise.

## Acceptance and verification

- Seed synthetic prompts, names, emails, tokens, paths, custom model names and exception strings; prove none enter persisted events or exported bytes. Reject unknown keys and oversized values.
- Verify preview/export equality, section exclusion, cancellation, expired snapshots, no hidden attachments, and no browser persistence or caching.
- Run disconnected and with outbound network attempts trapped; only explicitly bounded loopback service probes are permitted. No upload when connectivity returns.
- Verify retention decreases, age expiry during a long session, count/byte limits, concurrent writes, clear-diagnostics behavior, and preservation of source files and conversation data.
- Test missing/corrupt catalog, missing UI state, full/read-only disk, drive removal/replacement, symlinks, unavailable service and probe timeout. A failing diagnostic collector must not break the app.
- Test packaged capability labels and route authorization separately from development mode. Verify browser download and native save behavior with a fixture workspace.
- Run focused tests alongside existing `tests/test_web_runtime.py`, `tests/test_ui_memory.py`, `tests/test_runtime_context.py`, launcher tests and Settings/browser coverage. Use disposable fake-SSD fixtures.
- Before any future PR, run repository-required checks: `python3 -m unittest discover -s tests -v`, `bash -n bootstrap.sh`, `make plan`, and `make content-plan PROFILE=starter`, plus appropriate frontend checks. Verify the approved publishing account separately before GitHub activity.

## Limits of this review

This plan is based on source inspection only. No tests were run because application code was not changed. Native save integration, exhaustive third-party log behavior and actual packaged-runtime coverage require implementation-time verification. Existing legacy logs are outside the proposed report format; their privacy/rotation behavior must not be advertised as fixed by adding the new store.
