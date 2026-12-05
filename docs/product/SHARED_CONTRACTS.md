# Shared frontend and service contracts

Status: adopted under UP-00. [UPI-01](UPI_01.md) implements C-01–04 and C-07 foundations for review; C-05/06 and production consumer integration remain later slices. Owning decisions: D-02, D-03, D-04, D-06 in the [product baseline](README.md). This document defines required semantics.

## Runtime boundaries

| Domain | Shared behavior | Desktop adapter | Mobile adapter |
| --- | --- | --- | --- |
| Catalog | Identity, revision, provenance, taxonomy and pack references | Existing registry/SQLite plus an explicit exporter mapping | Validated per-root exports and IndexedDB |
| Read | Action capability, file limits, integrity and safe unavailable states | Confined SSD access through loopback FastAPI; allowlisted app handoffs | User-selected Files and verified OPFS copies |
| Search | Defined metadata mode with explicit optional modes | SQLite metadata/FTS and optional semantic services | Bounded metadata search initially |
| Operations | Progress, cancellation, verification, failure and recovery meanings | Download/index workers and job endpoints | Browser copy/verify/remove state machines |
| User state | Managed positions, bookmarks, preferences, retention and scoped deletion | SSD-local UI store | IndexedDB under the mobile origin |
| Integrations | Capabilities, consent and provider-specific identity | Registered native apps | Share/export and optional Drive provider |

Frontends consume normalized domain results, not raw SQLite rows or browser storage records. The mobile adapter does not have to implement FastAPI endpoints or run Python. Desktop remains bound to loopback; any future phone-to-Mac service requires a separately reviewed authenticated transport and offline fallback.

## C-01 Identity and catalog mapping

Canonical item references are `(library_id, item_id)`; content state additionally records `revision` and `sha256`. A library is an explicitly approved exported root, not the whole drive. Overlapping roots remain separate library identities until an explicit reconciliation operation. A hash identifies bytes, not ownership or a logical document. A basename or SQLite row ID must never be used as cross-device identity.

The exporter owns a durable SSD-local identity manifest mapping approved roots and logical items to export IDs. It is outside the rebuildable index, excluded from Git, unaffected by activity retention, and included in an explicitly defined metadata-backup category. [UPI-01](UPI_01.md#durable-identity-migration-and-recovery) defines its path and atomic recovery/backup mechanics. Reindexing must not regenerate identities. Copies on separate devices retain exported IDs. Ambiguous personal-file moves require reconciliation rather than silently associating a different document. Moving an item to a different export root requires an explicit identity mapping; it is not transparent by default.

| Desktop value | Shared/mobile meaning | Required normalization |
| --- | --- | --- |
| Registry source id / indexed content_id for registered items | source_id | Do not substitute the index source_id, which currently holds a pack ID |
| SQLite id and registered UI ID | Adapter lookup key | Keep device-local; bridge through the durable export manifest |
| name, size, source_version | title, size_bytes, edition | Preserve exact known values; no guessed size or edition |
| SSD-relative path | Root-relative path | Resolve within the approved export root; reject traversal and escaping symlinks |
| source_published_at | published_at | Preserve publication meaning and known precision; never replace with export time |
| source_verified_at epoch | verified_at UTC date-time | Preserve the instant; null/absent means unknown |
| last_verified / current size/hash check | integrity_verified_at | Local byte integrity, not source review or publisher authentication |
| Trusted publisher checksum evidence | publisher_sha256_verified and checksum | Only assert verified for recorded matching evidence for the same bytes |

Registered and personal requirements follow the [mobile catalog contract](../mobile/storage-and-content.md#provenance-mapping). Schema validation is insufficient for source authenticity, cross-field checksum equality or path confinement. The exporter and consumer must perform their respective checks. Dates/unknown states and rights must survive round trips.

`schemas/mobile/` remains the original v1 export proposal. The executable [product v1 profile](../../schemas/product/README.md) preserves its fields, adds optional categories/notice and defines mandatory bounds/format checks. It does not replace desktop source registries or physical database schemas. UPI-01 adds shared adapters and compatibility tests for existing CLI/API callers.

## C-02 Common metadata search

Expose an explicit metadata mode; preserve existing desktop search defaults. Query normalization is NFKC followed by Unicode default case folding, with a pinned Unicode version shared by both adapters in UPI-01. Trim and split on Unicode whitespace. Every resulting term must occur as a substring in at least one normalized title, filename or individual tag; terms may match different fields. An empty query lists eligible items. Do not strip accents or add stemming silently.

Filters intersect the text result: source/library, category/type and declared action availability. OR within a multi-value filter, AND across filter dimensions. Reject unsupported filters with a structured reason rather than ignoring them. Exclude malformed records; keep unavailable but valid catalog items unless an availability filter removes them.

Default order is normalized title, then library_id, then item_id using a documented code-point comparison. The common mode does not promise ranked full-text matches. Pagination uses a catalog snapshot/revision token; a refresh invalidates that token with an actionable restart response instead of silently skipping/duplicating records. The typed contract defines bounded page sizes and catalog-input limits before implementation. Golden fixtures include Unicode, identical titles, duplicate basenames, missing tags, unavailable items and page boundaries.

## C-03 Capability, location and readiness

Model these dimensions independently:

- Location: SSD source, phone copy, or provider reference; multiple locations may coexist.
- Access: catalog known, authority/selection needed, source readable, or unavailable with reason.
- Reader capability per action: supported, unsupported format/codec, app needed, runtime needed, or online required.
- Copy integrity: absent, queued, copying, verifying, ready, failed, deleting.

An action is Ready offline only when its required bytes, read authority, reader/runtime and integrity conditions hold. On iPhone is a location label, not proof of readability. Availability is rechecked at use; file selection is not permanent authority. Capability results include a stable reason code and a typed recovery action; frontends own accessible localized wording. Never attach arbitrary executable command strings to recovery actions.

## C-04 Operations and errors

Normalize a job with operation ID, kind, target reference, destination, state, completed/total bytes when known, cancellation capability and structured error. States are queued, running, verifying (when applicable), completed, cancelled, failed; removal additionally exposes its deleting phase. The adapter maps existing job states without changing old callers.

Only a verified copy can complete successfully. Cancellation and failure identify owned temporary data and a retry policy. Retries must not duplicate completed writes or erase originals. Error categories include source_unavailable, permission_required, unsupported_capability, invalid_contract, incompatible_version, integrity_failed, quota_exceeded, cancelled, and conflict. Unknown errors remain visible and do not fall back to network services.

## C-05 Managed positions and preferences

Positions identify library/item/revision and a locator kind. Initial managed locators are Unicode scalar offset for UTF-8 text, zero-based page index for PDF, and finite nonnegative seconds for supported audio/video. Images have no position. Store enough context to validate bounds; reject NaN, negative values and out-of-range locators. A new content revision requires reconciliation, not blind reuse of old offsets. External apps without supported callbacks expose only last-opened activity, not a managed position.

Shared presentation preferences include text size, theme/contrast and reduced motion with versioned keys and defaults. Device app paths, model selection, file grants, OAuth credentials and storage locations are device-local and never transferred.

Position/recent activity follows D-04 retention and auto-save. Explicit bookmarks are user-owned records with their own delete action; they are included in a confirmed Delete memory preview. Clear activity removes only positions/recents. Reset preferences does not delete content or memory. Desktop sensitive state stays SSD-local with no-store responses; mobile state lives under its browser origin. Browser eviction is a recoverable loss, not guaranteed persistence.

## C-06 Explicit state transfer

UPI-04 defines a separate versioned JSON envelope for positions/bookmarks, not an extension that silently turns catalog refresh into synchronization. Include format version, library/item/revision references, typed locator/bookmark payloads, opaque record/operation IDs, originating device ID and monotonic change counter, plus deletion markers. No prompts, chat histories, file bytes, tokens, personal absolute paths or device app settings are included.

Import is explicit and bounded: validate input before allocation, preview changed/conflicting/deleted records, then commit atomically. Re-importing an operation is idempotent. Divergent edits preserve both candidates until the user chooses; do not blindly select the furthest position or latest wall-clock timestamp. Unknown content revisions and library IDs remain unresolved, not silently rebound by basename/hash.

Retain deletion knowledge so an older package cannot silently resurrect cleared records. If this ledger is compacted, advance a state epoch and reject older packages unless the user explicitly reviews restoration. Define epoch reset and package cleanup UX before claiming deletion continuity. Exports are sensitive user-owned files; clearing local memory cannot erase previously exported files on another device. Disclose that limit.

No background cloud sync or automatic SSD write-back is implied. Native-reader progress without a callback is explicitly unsupported. State transfer must work without a live Mac service or internet connection.

## C-07 Versioning and validation

UPI-01 pins schemas, Unicode behavior, supported versions and fixture hashes. Python and TypeScript validators must enable required date/URI format checks; a validator that treats formats only as annotations cannot claim full conformance. Additive fields may be ignored only where specified; unsupported major versions fail with recovery guidance.

Cross-language tests compare normalized semantic results using the same fixtures. Domain invariants, ID uniqueness, reference existence, hash equality, path confinement, migration interruption and source evidence are tested beyond JSON Schema. Migrations preserve old consumers or provide explicit reversible transitions and backups. Mobile storage changes never authorize relaxing desktop cache/privacy boundaries.

## Accepted Maps integration — 2026-11-15

Map packages require versioned mapping to the existing catalog identities; package IDs, catalog item IDs and content revisions are distinct concepts. The [Maps package manifest](../maps/DATA_PACKAGES.md) is a target contract, not an implemented replacement for UPI-01/mobile schemas. Local installed/verification state is derived by the platform adapter rather than accepted from imports.

Expose rendering, geographic search and routing as separate capabilities with installed-dependency checks. Keep map pins/routes outside tile cache cleanup and outside existing reading-position transfer envelopes until a versioned extension defines their export/merge behavior. Shared changes require both-consumer conformance evidence.
