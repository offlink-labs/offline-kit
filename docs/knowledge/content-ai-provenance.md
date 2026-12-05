# Receipt-backed AI search and citations — phase 4

Implemented in `7da01e3`, deployed locally, and reindexed on 2026-11-25. The existing
[phase-3 deployment](download-tab-deployment.md), Library, Downloads, and legacy
CLI commands are preserved. Implementation tests use synthetic content; deployment
validation also reads the existing local library. No real transfers, model
invocation, or semantic-model provisioning occurred.

## Discovery is separate from evidence

`GET /api/content/search?q=...&limit=30` searches document and pack metadata from
the local catalog and installed receipts. Results distinguish `catalog_metadata`
from `receipt_metadata`, report installation and last-index text status, and
always have `evidence: false`. Frozen receipt metadata takes precedence for an
installed document edition; uninstalled editions remain discoverable. This API
never starts an install or creates an index.

Search shows these records separately under **Pack metadata matches**, with
**Not installed** or installed/indexed status. Summaries and titles help users
find content; they do not enter the answer-evidence index.

Explicit CLI catalog questions use the `catalog:` prefix:

```sh
python3 scripts/ai.py ask 'catalog: Python'
python3 scripts/ai.py ask 'catalog: Python' --json
```

These return deterministic, labelled metadata with catalog release/digest or
receipt references. They do not call a model. This is a keyword metadata lookup,
not a new general-purpose question classifier. Ordinary questions continue to
require eligible local passages. Browser Chat retains its existing model-readiness
controls; Search and the discovery API can browse metadata independently.

## Receipt-backed passage retrieval

The additive `library_passages_fts` index contains extracted representation
chunks, with links to document identity, receipt, representation ordinal, and
locator. It contains no catalog summaries or credits as searchable evidence.
`src/offline_kit/content_evidence.py` resolves those links against immutable
receipts and plans. Eligibility requires:

- A projection matching the active receipt snapshot and the phase-4 evidence
  version marker; an old phase-3 projection is not silently treated as current.
- Indexed text mapped to a selected representation and an active pack membership.
- A local projected file whose current SHA-256 and byte count match its receipt.
- The existing source-age limits; a new transfer/index timestamp does not make an
  old source verification date fresh. Currentness questions still require recorded
  source verification evidence.

The ordinary file retriever continues serving unmanaged files. Active and
historical managed paths are excluded from that fallback, as is the reserved
`knowledge/packs/` namespace. A missing, changed, superseded, or pending installed
file cannot regain eligibility through its old file-level FTS row.

Shared document/asset/member passages are deduplicated across receipts, while
citations retain active pack memberships. Matching documents with conflicting
active editions require an explicit supported version scope; otherwise retrieval
refuses rather than silently choosing an edition. Existing numeric version and
comparison-query behavior is retained.

ZIP-member documents use their exact extracted member. Collection archives use
member boundaries; PDFs use page boundaries. Source text that imitates generated
`[archive:...]` or `[page N]` markers is escaped in the derived extraction, so it
cannot forge a locator. Original downloaded bytes remain unchanged. ZIP names
with control characters or ambiguous marker delimiters are rejected.

Receipt citation metadata is kept out of the model prompt. The model receives
numbered local evidence blocks and the existing instruction to treat source text
as untrusted data. Model output does not determine provenance fields.

## Citation contract and compatibility

`ask()` keeps its existing `(answer, list[str])` default, and the default CLI still
prints an answer followed by `Sources:`. Additive `ask(..., structured=True)` and
CLI `--json` return structured references. The browser bridge uses structured
references; existing saved string citations still render correctly.

An `installed_passage` reference includes:

- Document ID/edition, title, credits, rights, and notice.
- Full receipt ID, catalog release, active pack memberships, asset ID/version,
  and exact SHA-256.
- SSD path, archive member where applicable, page/member/chunk locator, and a
  SHA-256 of the selected excerpt.
- Source URL, publication/verification dates, and the separate publisher-checksum
  verification claim.

Readable labels shorten receipt and hash identifiers; structured records retain
all digits. Chat displays credits and notices and expands full receipt provenance.
Citations survive conversation storage without flattening their fields.
`packages/contracts/src/contracts.ts` exports additive desktop citation types;
existing portable catalog/search schema versions are unchanged.

## Index migration and semantic freshness

The first index run upgrading a phase-3 catalog backs it up using the existing
`catalog.before-receipts-<timestamp>.sqlite` convention, adds the FTS table, and
builds receipt passages inside the same transaction as the file/document index.
The evidence-version marker is published only with that projection. Normal index
runs re-extract older PDF/ZIP adapters as needed for safe locator boundaries.

The authorized local deployment used the existing incremental index command:

```sh
make index
# Or force re-extraction while retaining surviving file IDs:
python3 scripts/index.py rebuild
```

These commands do not download anything. `make index` was run on the live workspace
after the user authorized deployment; a forced rebuild was unnecessary.

Semantic fingerprints now bind active receipts, projection text, and the current
bytes of indexed managed assets. Receipt changes, missing/changed files, and
reindexing invalidate stale semantic caches. Semantic entries retain structured
receipt provenance, and search reapplies source-age limits. Rebuilds remain
explicit and require an already-provisioned embedding model. Byte verification
adds local I/O; no target-M1 performance claim is made here.

## Validation

`tests/test_content_evidence.py` covers exact document/member/page attribution,
shared installs, stale dates, mutable local files, uninstalled summaries, missing
extraction, conflicting editions, projection migration, semantic invalidation,
CLI JSON compatibility, conversation persistence, metadata API read-only behavior,
and instruction/locator spoofing fixtures.

A four-query synthetic comparison preserves all three positive file-retrieval
hits and the one negative refusal. Receipt retrieval attributes each positive
hit to the expected document (3/3). This checks this fixture only; it does not
establish broad answer accuracy or close the M8 independent-holdout quality gate.
Existing AI/M8 retrieval, scope, synthesis, memory, Library, Downloads, and CLI
regression tests remain part of the validation set.

The new mocked browser suite checks metadata/non-evidence labels, structured
credits, locator/receipt links, and old string citations. Existing installed-pack,
download-category, and category-visibility browser suites are retained. The UI
build and TypeScript checks run through the verified offline build driver in a
temporary source copy. The validated bundle was subsequently deployed with a
backup of the previous served UI.

Validated locally on 2026-11-25:

- 335 focused Python regression tests passed, including 20 receipt-evidence tests.
- 72 shared Python/TypeScript contract conformance vectors passed.
- All four mocked browser suites passed: receipt citations, installed packs,
  download categories, and category visibility.
- Offline TypeScript checks and the production UI build passed.
- Bootstrap shell syntax, bootstrap planning, and starter content planning passed.

All transfers in tests used synthetic fixtures. No real content download was
performed. The following deployment record supersedes the implementation-only
status recorded in the source commit.

## Local deployment and reindex evidence

Deployment was explicitly authorized on 2026-11-25. Source commit: `7da01e3`,
with neutral agent authorship. Existing uncommitted Library empty-state edits
were preserved and included in the deployed bundle, but excluded from that commit.

- Offline build: `/private/tmp/phase4-deploy-50ncbec2/build-proof/result.json`.
  TypeScript and production bundling passed using the verified toolchain, staged
  npm archive, and existing cache; no dependency fetch was enabled.
- Rollback backup: `runtime/phase4-deployment-backups/20261125-210835/`.
  `catalog.sqlite` is a SQLite-consistent pre-index backup; `dist/` and
  `served-dist/` retain the prior UI. Only the identified loopback web process was
  restarted, using the existing isolated Python runtime on port 8011.
- Served HTML SHA-256 matched the built bundle:
  `d3cee894d02b5379822ccb57be2351c736b77e8a22440a09c6bfe191e4649eb4`.
- `make index PYTHON=projects/offline-lab/.venv/bin/python` completed with
  87 total files, 20 new/modified, 67 unchanged, zero deleted, and zero errors.
  `make index-verify index-stats` passed; SQLite integrity returned `ok`.
  The additive receipt passage table and schema version 2 are present.
- The live installation has no receipt registry or installed receipt-backed
  packs, so there are zero receipt passages. No legacy file was adopted into a
  receipt. Receipt citations and the evidence-version marker were validated with
  synthetic installations; this is not a real-pack end-to-end acceptance claim.
- Before/after hashes matched for the manifest and Library transfer state; the
  receipt registry remained absent. No real content downloads were started.
- The final isolated regression run passed all 335 tests with the existing local
  PDF adapter available. All 72 contract vectors and five mocked browser suites
  passed, including the preserved empty-base-category behavior.
- Live browser validation permitted only loopback GET/HEAD requests. Health,
  metadata non-evidence labels, Library categories, Download plan preview, and
  compact Back navigation passed. There were no browser errors, attempted
  mutations, or external requests.
- Live CLI checks passed for file-level FTS retrieval, legacy string citations,
  and structured `catalog:` metadata citations. Bootstrap syntax and both
  bootstrap/starter-content planning passed without transfers.
- Semantic search is disabled, its model list is empty, and no semantic index
  exists. No model was provisioned and no semantic rebuild was attempted.

For UI rollback, stop this loopback service, retain the current UI, restore a saved
bundle, and restart with the same isolated runtime. Index rollback is separate:
stop writers before restoring the saved SQLite database, and retain the current
database first. Do not replace content, receipts, or Library transfer state.
