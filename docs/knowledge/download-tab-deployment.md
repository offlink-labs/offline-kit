# Download tab: local deployment and validation

Date: 2026-11-25

The user authorized committing the remaining changes, reviewing the flow,
deploying locally, and validating without real downloads. Source implementation:
`29486bf` (catalog/receipts/Library indexing) and `4995ead` (category icons,
scrolling, and documentation). Existing Library changes were retained.

## Deployment

Built with `scripts/build_ui.py` using the verified offline Node/npm toolchain,
staged npm archive, and existing dependency cache. Build root:
`/private/tmp/download-release-2tv3y1h4`; proof is in its `build-proof/` directory.
TypeScript checking and production bundling passed. Existing large-chunk build
advisories remain. No dependency or content download was initiated.

The previous UI bundle is retained at
`runtime/download-update-backups/20261125-202659/dist/`; the original served
directory is also retained as `served-dist/` in that backup. The verified bundle
replaced `frontend/dist/`. Only the identified OFFLINE-KIT web process was restarted,
using the existing isolated Python environment and loopback port 8011. Bootstrap,
Ollama, model configuration, and the live index were not changed.

The authenticated served HTML matched the built HTML, SHA-256:
`ee5db33dd7749bcf54a7bb9afa1606ae3f8ea0026ffe34384898eb367ca3aa3d`.
Health returned `ready`. Existing persistent browser sessions remain supported;
a fresh login uses the restarted server's local credential.

## Validation evidence

- 196 focused Python tests passed: catalog, install receipts, indexing, legacy
  manifest/content/library commands, web/jobs, build-policy guard, and unified search.
- The download-category, installed-pack recovery, and category-visibility browser
  suites passed with mocked APIs. They exercised successful transfer/index flows,
  failures, retry without transfer, page/tab recovery, credits, and filtering.
- An additional synthetic desktop/mobile check verified icons for all 16 category
  buttons, the fixed five-row frame, internal scrolling, keyboard reachability,
  selection, and absence of horizontal page overflow.
- Live read-only checks passed for plan preview, source details, transfer/storage
  limits, compact Back navigation, reload, Library category icons/scrolling, and
  the disabled download control when the browser reports offline. At desktop
  width, list and plan remain side by side; compact widths use the existing
  two-step navigation.
- Live browser validation restricted traffic to the loopback service and allowed
  only GET/HEAD requests. No mutation or external request was attempted, and no
  browser runtime errors occurred. The offline check simulated browser connectivity;
  it was not a physical Wi-Fi-disconnection acceptance test.
- The live API returned 16 registered packs, 12 visible categories, and zero
  receipt-backed installations. Existing legacy downloads remain available in
  Library; this deployment did not adopt them or create receipts. Receipt recovery
  and indexing completion were tested with synthetic workspaces only.
- Before/after hashes matched for `index/catalog.sqlite`, `index/library-state.json`,
  `config/library-packs.json`, and the presence/content of
  `runtime/content/registry.json`. Zero real downloads or live reindex jobs ran.

## Rollback and remaining scope

For a UI rollback, stop the loopback web service, retain the current bundle, restore
one of the saved bundles to `frontend/dist/`, and restart with the same isolated
Python environment and loopback binding. This restores the UI only; source commits
remain separately reviewable. Do not overwrite content, receipt, or index files
as part of a UI rollback.

The current Download tab updates are locally deployed. AI receipt-based retrieval
and citations, remote catalog hosting/refresh, and curated pack rollout remain
later phases. Real-transfer and target-device end-to-end acceptance were deliberately
excluded from this validation because the user prohibited real downloads.
