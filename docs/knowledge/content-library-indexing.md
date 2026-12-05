# Receipt-backed Library and indexing lifecycle

Implemented in `29486bf`, with category and documentation updates in `4995ead`.
[Local deployment and read-only validation](download-tab-deployment.md) passed
on 2026-11-25. That deployment did not reindex or download content; the later
[phase-4 deployment](content-ai-provenance.md) reindexed existing local files. Phase 3 adds an installed-pack document view without replacing the existing
subject categories, file browser, readers, Downloads flow, or CLI search output.
No live content transfer, catalog migration, deployment, or runtime restart is
part of implementing this code.

## Data and provenance

`src/offline_kit/content_index.py` reads active installation receipts and their
immutable plans. It never uses the current catalog for installed titles, editions,
credits, rights, notices, document membership, or representation selection.
The ordinary file index still uses the current catalog for uninstalled registered
files; receipt metadata takes precedence for installed paths. Legacy source IDs
and source filters remain compatible.

SQLite contains additive `library_packs`, `library_documents`,
`library_memberships`, `library_representations`, `library_document_chunks`, and
`library_meta` tables. Document identity is the digest of its frozen document
record. A document shared by packs appears once in the all-packs view, with
separate pack memberships and receipt-specific representations. The existing
`files`, `chunks`, and FTS tables retain their roles and numeric file IDs.

Before parsing installed files, the indexer verifies their bytes against receipt
SHA-256 and size. Changed aliases receive no installed-document text or license
in either projection. Missing files and failed optional downloads remain visible
as unavailable documents. Unsupported formats, metadata-only policy, empty text,
and parser failures have explicit statuses; completing indexing does not imply
that every document is searchable. Status describes the last index run, not a
continuous filesystem monitor.

ZIP document extraction opens the exact member recorded in the receipt, through
the existing bounded parser subprocess. Duplicate member names, unsafe archives,
encrypted members, unsupported formats, and missing members are not silently
accepted. Member text is associated with its own document and locator. Text that
looks like an archive marker cannot assign another document's authorship.
PDF extraction retains the existing bounded parser and page locators. No archive
is unpacked onto the drive. Installation objects and receipts remain immutable.

## Migration and recovery

The first index connection upgrading an existing file catalog creates an
exclusive SQLite backup named `index/catalog.before-receipts-<timestamp>.sqlite`
before adding the receipt tables. New table creation is transactional. Backups
are retained; automatic cleanup is not implemented.

The indexer takes the installation lock for the entire receipt-backed scan,
preventing activation during indexing. File updates and document projections
commit in the same SQLite transaction. The committed receipt snapshot digest is
the authoritative completion marker. Only after that commit does the indexer
clear active receipts' `index_pending` flags and persist
`runtime/content/index.json` as completed. Failed scans retain the prior index;
failed or interrupted runs can be retried with the already-downloaded files.
A crash after SQLite commit but before registry acknowledgement leaves a valid
projection; the next index run also reconciles the pending flags.

Existing `make index` and `scripts/index.py run` continue working. The additive
`scripts/index.py rebuild` command forces re-extraction and rebuilds receipt
projections transactionally while preserving surviving file IDs. These commands
never download content. Rebuild repairs derived rows; a structurally corrupt
SQLite database may require restoring the retained backup before running again.

## Library and Downloads

`GET /api/library/packs` returns installed pack counts, documents, frozen credits,
representation statuses, bounded text previews, and indexing lifecycle state. It
supports `pack`, `q`, `offset`, and `limit` (maximum 100). Missing/stale projections
show receipt metadata with pending status rather than old document text. Missing
or invalid live catalog metadata does not prevent installed-pack browsing.

Library's **Installed packs** section provides a pack filter and document search,
credits, original source links, receipt links, extracted text previews, and the
existing reader/item actions for individual files. Search checks installed
metadata and extracted document text; results are unique by document identity.
Existing subject/file counts still count files, while installed-pack counts count
documents. An archive can therefore be one file and several pack documents.

Both Library and Downloads discover pending/failed indexing from durable local
state after a page or server restart. **Retry Library indexing** starts an index
job without starting a transfer. Concurrent requests to a running index job in
the same server reuse its job. A stale persisted running marker without an active
operation lock becomes retryable. Existing automatic refresh after a successful
download remains intact, including category navigation.

## Validation and boundaries

Automated tests use temporary fake SSDs and synthetic sources only:

- `tests/test_content_index.py`: immutable provenance across catalog changes,
  shared documents and ZIP members, spoofed member markers, optional failures,
  changed/missing files, metadata-only policy, install/index locking, rollback and
  retry without transfer, migration backup, rebuild, and restart recovery API.
- Existing content/catalog/install/manifest/library/index/web/job/security-gate
  regression suites remain applicable.
- `frontend/tests/check-installed-packs-browser.py` exercises page reload, failed
  indexing and retry, filtering, credits, preview, and search with mocked APIs.
- Existing download-category and category-visibility browser suites verify that
  navigation, refresh, and import behavior remain intact.

The UI is built and type-checked with the verified offline build driver in a
separate temporary source copy. No generated UI replaces the live build.

Phase 3 supplied receipt/document/chunk mappings. The follow-on
[phase-4 implementation](content-ai-provenance.md) now connects them to AI
retrieval and citation contracts, now deployed locally with the existing library reindexed. ZIP member previews currently support
the text formats handled by the bounded extractor, not embedded PDF/ebook
readers. Real content quality, target-device performance, and manual accessibility
validation remain separate from synthetic test evidence.

### Recorded implementation checks (2026-11-25)

The focused Python regression run passed 195 tests across content catalog,
installation, indexing, legacy manifest/content/library commands, web, jobs,
UI build-policy, and unified search. The job suite then passed all 8 tests after
adding the running-index deduplication case (196 distinct passing tests overall).
The three browser scripts listed above passed against the isolated production
build. The verified offline UI build passed TypeScript checking and bundling;
existing large-chunk advisory warnings remain. `bash -n bootstrap.sh`, `make plan`,
`make content-plan PROFILE=starter`, and `git diff --check` passed. The live
`runtime/content` directory was not created. No live index rebuild was run.
