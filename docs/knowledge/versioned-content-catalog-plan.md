# Versioned content catalog implementation plan

Date: 2026-11-25
Status: phases 1–3 committed locally in `29486bf`; phase 4 committed locally in `7da01e3`
with validation recorded in [AI provenance](content-ai-provenance.md). Phases 5–6
remain planned. Phase 4 is deployed locally and the live index has been refreshed.
The phases 1–3 app has been [deployed locally](download-tab-deployment.md).
No remote publication or live content migration was performed.

Phase 1 delivery and migration usage are recorded in
[Content catalog v3](content-catalog-v3.md). The live registry remains v2 and the
existing Library/Downloads behavior is preserved. Phase 2 delivery and recovery
usage are recorded in [Installation plans and receipts](content-installation-receipts.md).
Phase 3 behavior and validation are recorded in
[Receipt-backed Library and indexing lifecycle](content-library-indexing.md).

## Outcome and scope

Evolve the existing content registry into a versioned JSON catalog of curated,
multi-document packs. Users can inspect contents and credits, download a chosen
edition, find its documents in Library, and receive local AI answers with citations
that identify the actual installed document edition and passage.

Publish static JSON initially. Keep a bundled catalog and a last-known-good local
copy so browsing, reading, search, and AI retrieval remain offline. Catalog refresh
is an explicit online action. Refreshing metadata does not download content.
Use publisher download URLs by default; permit reviewed mirrors independently
per asset. Cloudflare hosting configuration and content mirroring are later
deployment work, not prerequisites for the local catalog implementation.

## Baseline behavior and integration points

This baseline describes the starting point for the plan. Phases 1–4 below are
now implemented; the linked delivery notes describe the current code.

- `config/library-packs.json` schema v2 separates packs from sources, but each
  source belongs to one pack and conflates a document with its downloadable file.
  Most populated packs currently register one asset; a ZIP or ZIM can contain
  many documents internally.
- `scripts/manifest.py` validates manifests and supports v1-to-v2 migration.
  `scripts/content.py`, `scripts/library.py`, and the Makefile implement existing
  profile selection, planning, bounded transfers, verification, and refresh.
- `index/library-state.json` records local transfer state. `scripts/index.py`
  currently derives provenance from destination paths in the current manifest.
  This must change before remote catalog updates can safely introduce editions.
- `src/offline_kit/web.py` exposes pack plans, jobs, Library, and search;
  `frontend/src/Downloads.tsx` now indexes completed UI downloads and supports
  refresh retry. CLI installs retain explicit indexing. This updates the earlier
  conversational description that all downloads required manual indexing.
- `frontend/src/Catalog.tsx` and `packages/contracts/category-formats.json`
  provide Library subject categories. Pack membership supplements these subjects;
  a newly published pack does not create a new category automatically.
- `scripts/index.py` stores file provenance and chunk locators in SQLite;
  `scripts/ai.py` retrieves local passages and builds citations. ZIP text and PDF
  extraction are bounded; ZIM uses native search; unsupported binaries remain
  metadata-only. Optional semantic indexes already have freshness checks.
- Related contracts: `docs/CONTENT.md`, `docs/knowledge/subject-categories.md`,
  `docs/knowledge/search.md`, `docs/ai/rag.md`, and `docs/product/`.

## Catalog model

Use schema v3 for the new authoring format, validated with JSON Schema plus
semantic checks. Maintain distinct concepts for schema version, catalog release,
pack edition, document edition, and exact asset identity.

| Record | Required purpose and fields |
| --- | --- |
| Catalog release | Schema version, immutable release ID, publication time, minimum supported client/catalog capability, pack editions, document editions, assets |
| Pack edition | Stable pack ID, immutable edition, title, description, language, topics, intended audience, ordered document-edition references, required/optional membership, reviewed compatibility |
| Document edition | Stable document ID, immutable edition ID, title, author/publisher where known, language, source page, publication date or explicit unknown, curator summary and its origin, topics, attribution and license records, available representations |
| Asset | Stable asset ID and immutable version, HTTPS download URL, original source URL, format, exact bytes and SHA-256 for published immutable releases, connector/index policy, approved mirrors, optional publisher checksum and verification evidence |
| Representation | Document-edition-to-asset mapping, format, and optional safe archive-member locator; distinguishes alternate PDF/EPUB formats from multiple required parts |
| Installed receipt (local only) | Catalog release, selected pack/document editions, asset digest, local path, transfer/verification dates and results, frozen attribution, representation/locator mapping, lifecycle status |

An archive is one transferred asset with potentially many document representations.
Enumerate known members with safe relative locators when document-level access is
supported. A collection whose individual contents are unknown remains a collection
record; do not invent titles or claim individual-document support.

The same document edition may belong to multiple packs. Fetch an exact asset once
and associate it with each relevant pack. Different formats are explicit choices,
not automatic duplicate downloads. Preserve source-specific provenance even if
identical bytes are shared; a hash alone does not establish document authorship.

## Attribution and trust

Each document edition carries creator/publisher credits, original source page,
license identifier or exact license text, license URL, required attribution text,
copyright notices, modification notes, and review status/evidence. Model unknown
values explicitly. Keep publisher statements distinct from curator summaries.
For mixed-license archives, preserve member-level exceptions and bundled notices.

Expose credits in Download plan details, Library document details, and an offline
attribution export (`SOURCES.md` plus machine-readable JSON). AI citations link to
document details and show title, publisher when known, edition, and passage locator.
Keep required notices available offline alongside installed content.

Track permission to link/download separately from permission to redistribute.
Unreviewed redistribution never enables a mirror. Existing unresolved license
records survive migration as unresolved; schema validation is not rights review.

Distinguish locally recorded hashes, curator-pinned release hashes, and independently
verified publisher hashes. A trusted catalog signature authenticates catalog
publication, not the publisher's authorship or accuracy of its content.

## Release, refresh, and installation lifecycle

1. Validate an authored catalog and publish an immutable release plus a small
   latest-release descriptor. Pin exact asset bytes; do not silently replace an
   asset at an existing release identity. Mutable upstream URLs may be used only
   with a pinned expected digest; changed bytes require a new reviewed edition.
2. Fetch metadata only through explicit refresh, with byte/time limits and
   supported-schema checks. Before remote adoption, verify a signed release
   descriptor using a bundled public key and verify the catalog digest. Specify
   key rotation, signed withdrawal notices, and explicit rollback behavior.
   Reject unexpected older releases; preserve the cached catalog on failure.
3. Show available changes: added/updated documents, changed notices, download
   bytes, temporary storage needs, and currently installed editions. Estimate
   storage conservatively, including staged replacements and retained editions.
4. Confirm a specific pack edition and representations. Resolve a fixed plan;
   catalog refresh during a transfer must not change that plan. Use the existing
   bounded downloader, safe resume, directory pinning, and verification machinery.
5. Stage changed assets; verify them; persist receipts and notices; activate the
   pack edition only when its required assets are ready. Report partial transfers
   separately. Failure/cancellation preserves the previous active edition and
   allows retry of missing assets. Optional failures do not imply full completion.
6. Refresh the local index after successful UI installation, then expose the pack
   in Library. Persist the refresh-needed state so reloads/restarts can recover.
   Index failure is distinct from transfer failure and retry never redownloads
   verified files. CLI indexing remains explicit for compatibility.
7. Removing a document from a published pack does not delete local files. Removal
   is explicit and reference-aware: preserve assets shared with other installed
   packs and independently retained documents. Keep a recoverable prior edition;
   storage cleanup remains explicit.

Choose managed versioned destinations for new editions through a local installation
policy; remote metadata cannot choose arbitrary filesystem paths or commands.
Adopt existing files in place during migration. Receipt/activation writes must be
atomic or recoverable after interruption, including a crash between file publication
and state persistence. Existing known-good installed receipts override current
remote metadata when indexing installed files.

## Library and AI behavior

Library gains a pack filter and pack detail view with document count, installed
edition, available update, credits, and per-document readiness. Documents continue
to appear in existing subjects and format categories. Shared documents appear once
in normal results while retaining all pack memberships.

Separate availability from readability and search eligibility: downloaded,
indexing, searchable text, metadata-only, reader required, or processing failed.
Opening an archive member depends on supported reader capabilities; downloading
an archive is not a promise that every member can be opened individually.

Maintain a metadata search index for discovery, including available but uninstalled
documents, and the existing local passage index for answering content questions.
Label discovery results with installed status. Catalog summaries can answer catalog
questions such as which pack covers a topic, with a catalog-release citation; they
cannot serve as evidence for claims about document contents. No AI-triggered silent
download or external search follows a discovery match.

Carry document ID, edition, asset digest, representation/member, and chunk/page
locator through FTS results and citations. Installed receipts supply attribution.
Filter retrieval to active installed editions by default; permit explicit older-
edition selection. Respect existing source-date eligibility and resource limits.
Metadata changes must not advance publication or verification dates. Invalidate
affected semantic indexes when document identity, text, or active edition changes;
retain FTS fallback without requiring model downloads or graph infrastructure.

## Implementation phases and acceptance gates

### 1. Schema and deterministic migration — implemented locally

Add `schemas/content/catalog-v3.schema.json`, fixtures, and a shared catalog loader
(proposed `src/offline_kit/content_catalog.py`). Extend `scripts/manifest.py` with
v3 validation and deterministic v1/v2 migration. Preserve pack/source IDs through
explicit legacy aliases, profiles, paths, placeholder rules, notices, and enabled
flags. Do not rewrite existing files or fabricate hashes/credits during conversion.
Migrated incomplete entries remain local legacy records until publication-ready.

Gate: equivalent offline plans for existing inputs; multi-document/multi-pack and
archive examples validate; dangling references, incompatible versions, unsafe
locators, destination conflicts, and misleading verification claims fail clearly.

### 2. Immutable plans and local installation receipts — implemented locally

Update `scripts/content.py`, `scripts/library.py`, and `src/offline_kit/web.py` to
use the shared model. Add recoverable versioned receipts and plan IDs; preserve
CLI compatibility and existing state migration. Implement deduplication, required
versus optional handling, staging, active-edition selection, and attribution export.
Derive legacy API views from the shared model rather than maintaining two registries.

Gate: temporary-SSD tests demonstrate shared-asset reuse, partial failure, hash
mismatch, cancellation/resume, interrupted activation, offline restart, and preserved
previous editions. Exports reproduce installed attribution independently of updates.

### 3. Library integration and indexing lifecycle — implemented locally

Extend `scripts/index.py` with document editions, representation mappings, pack
memberships, and receipt-derived provenance. Add a backed-up SQLite migration and
rebuild path. Update web contracts, `frontend/src/Downloads.tsx`,
`frontend/src/Catalog.tsx`, and navigation in `frontend/src/App.tsx`. Reuse current
subject-category behavior and make index completion/retry recoverable after restart.

Gate: a pack with several documents produces accurate Library items, counts,
credits, and filters; shared assets and archive members are not duplicated or
misattributed. Partial/unsupported content has honest status. Index retry requires
no transfer; catalog refresh cannot relabel old installed content.

### 4. AI discovery and evidence attribution — implemented locally

Extend metadata discovery and passage contracts in `src/offline_kit/search_results.py`,
`scripts/ai.py`, applicable product contracts/bridge, and semantic fingerprints.
Add structured citations without breaking existing CLI citation output. Keep
document text and untrusted metadata as data, never executable instructions.

Gate: retrieval fixtures cover uninstalled metadata, summaries without local text,
shared documents, stale sources, conflicting editions, archive members, page
locators, and missing extraction. Content answers cite eligible installed passages;
catalog-only queries are explicitly sourced to the catalog. Measure recall and
citation correctness against the existing retrieval baseline.

### 5. Static publication and explicit refresh

Add a reproducible catalog release builder, validation/report command, signed
descriptor format, and client refresh/cache support. Stage release artifacts locally
first. Deploy catalog JSON through a Cloudflare static endpoint when deployment is
authorized; use R2 only where object storage is useful. Keep signing secrets outside
the repository. Publication checks reject private paths, credentials, and installed
state. Content mirroring requires a separate approved asset list.

Gate: invalid signatures, unsupported schemas, oversized/malformed metadata,
interrupted fetches, rollback attempts, and unavailable hosting preserve the working
catalog. Repeated builds from identical inputs reproduce the same release digest.
Disconnected clients retain full local functionality.

### 6. Curated pilot and rollout

Curate one useful pack with several documents, reusing current reviewed sources
where suitable. Verify exact editions, attribution, permissions, hashes, formats,
and storage budgets before publication. Use synthetic assets for automated tests;
perform real downloads only through an explicitly reviewed transfer plan.
Introduce v3 reading before switching the published authoring source to v3.
Retain v1/v2 import compatibility and document downgrade/export limitations.

Gate: review the full refresh → plan → download → verify → index → Library → cited
answer journey, then repeat offline. Record target-M1 memory/latency and storage,
reader limitations, and manual accessibility outcomes separately from fixture tests.

## Validation and delivery boundaries

Extend existing manifest, content, library HTTP, index, AI, and web suites using
temporary fake-SSD fixtures with mock networking. Add focused browser checks for
pack contents, attribution, update review, indexing recovery, and Library navigation.
Run repository-required Python, shell syntax, and offline plan checks before a PR,
plus frontend type/build and applicable shared-contract checks for changed consumers.
Never validate by mutating the live SSD catalog or fetching real pack content.

Deliver each remaining phase as a reviewable change. Preserve the committed
Library subject categories, Downloads navigation, legacy CLI commands, and
receipt-backed indexing workflow when extending discovery and citations.

Phases 1–3 are committed in `29486bf`. Their fixture checks and isolated UI build
do not imply deployment, live registry conversion, remote publication, or target-M1
acceptance of the new pack workflow. Phase 4 AI discovery and receipt-based evidence attribution is now implemented
and deployed locally with an authorized reindex; catalog hosting and curated
rollout remain later work.
