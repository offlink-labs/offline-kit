# Storage and content specification

Status: proposed. Related contract: [catalog schema](../../schemas/mobile/catalog.schema.json).

## Storage locations

| Data | Location and lifecycle |
| --- | --- |
| PWA shell/fonts | Phone browser cache, installed from HTTPS |
| Exported catalog | SSD content root, optionally cached on phone |
| SSD originals | Existing user-selected content root |
| Explicit saved copies | Phone OPFS, removable by item or pack |
| Positions/settings | IndexedDB, with user clear controls |
| Temporary transfers | Staging area, cleaned after cancellation/failure/recovery |
| Desktop source/runtime | Existing SSD paths, managed by desktop tooling |

The current desktop instructions use APFS (Encrypted). MOB-01 tests that drive's unlock and access flow first. Do not reformat or rearrange user content as a prerequisite. Any additional filesystem test uses a separate test device.

## SSD selection boundary

Existing content remains in knowledge/, maps/, media/ and their subfolders. Export a separate catalog for each explicitly approved content root; do not require moving files into a new common folder or selecting the volume/repository root. Start with the narrowest useful existing folder. Each exported root has its own stable library_id. Users may add several roots; the My SSD view aggregates them while bindings, item IDs, positions and saved revisions remain namespaced by library_id. A pack references items within its own catalog only; cross-root packs are deferred.

For example, a catalog rooted at knowledge/ uses path medical/guide.pdf for knowledge/medical/guide.pdf; a separate catalog rooted at media/ uses path movies/example.mp4. The future exporter accepts an approved root, preserves originals, and writes catalog.json there only through an explicit export operation. The PWA reads that catalog when the user selects its containing folder. Validate and strip only the selected folder's leading path component from webkitRelativePath before matching catalog paths. Folder names alone never establish identity. A separately selected catalog grants metadata access only; it does not bind its neighboring files.

Never instruct users to select the SSD root containing runtime/, cache/, projects/, credentials or private chat state. The exporter allowlists approved records; the PWA ignores non-catalog entries returned by a folder picker. This application filter cannot prevent the browser/OS from enumerating or staging other files in the selected folder. Explain this before selection and offer a narrower root or individual-file fallback if needed. MOB-01 must measure representative root sizes, nesting and staging before this workflow is accepted. Deeper-root exports use their own stable library IDs and relative paths; overlapping roots must not silently merge library identities.

## Catalog contract

Catalog paths are relative to the folder the user selects. Include only approved library content. Exclude runtime caches, credentials, personal projects by default, and private chat records. Each library has a stable library_id, schema_version, revision and generated_at. Each item has a stable ID, content revision, title, relative path, MIME type, size and SHA-256. Pack records reference item IDs.

The exporter writes a temporary catalog, validates it, then replaces the prior export safely. Exporting is a future MOB-03 desktop integration. The JSON example is synthetic; both fixture hashes describe empty files, and its example.invalid source URL is not a fetched or validated source. This unreleased v1 proposal is being revised in place; there are no deployed mobile catalogs to migrate.

Application validation supplements JSON Schema: enforce unique IDs and paths, existing pack references, bounded bytes/record count, normalized relative paths, and rejection of dot segments, absolute paths, URL schemes, encoded traversal, backslashes and symlink escapes in the exporter. Reject unknown schema major versions. Optional additive fields may be ignored by older readers.

Search initially covers metadata. Full-text indexing is an opt-in later decision with size disclosure. Refreshing a catalog does not grant file access.

## Provenance mapping

MOB-03 must preserve the desktop source contract in [SPEC.md](../SPEC.md#5-source-and-content-contract) and [CONTENT.md](../CONTENT.md), including medical publication dates and source-review dates. Every item declares source_kind as registered or personal. Registered items require a nonempty source_id, source_url and license; reject incomplete registered records with an actionable exporter error rather than relabeling them personal. Personal files may omit these fields, but known provenance and usage restrictions must be retained. Missing optional values are omitted, not replaced with fabricated dates, empty strings or claims of public-domain status.

| Desktop metadata/evidence | Mobile field | Meaning |
| --- | --- | --- |
| Source registry id (also indexed content_id for a registered asset) | source_id | Registered source identity; the current index source_id contains a pack ID and must not be substituted |
| source_url, license | source_url, license | Preserve source location and rights/attribution notes |
| Registry version/edition or index source_version | edition | Publisher version/edition; independent of the mobile item revision |
| Registry published_at or index source_published_at | published_at | Known publication timestamp, preserving timezone and precision supplied by the registry |
| Registry verified_at or index source_verified_at | verified_at | Last documented source review; convert epoch values to UTC date-time without changing the instant |
| Hash of the exact exported file bytes and time checked | sha256, integrity_verified_at | Local integrity evidence; never a source-review or publication date |
| Trusted publisher checksum and recorded successful comparison for these bytes | publisher_sha256, publisher_sha256_verified | Publisher authentication evidence, separate from a locally calculated hash |

The exporter must verify that the recorded size/hash still describe the exported file; rehash changed or uncertain files. Set integrity_verified_at to the actual local check time, never use that time to populate verified_at. Export publisher_sha256_verified=true only when trusted publisher-checksum provenance and a successful match for the same bytes are recorded; require publisher_sha256 and equality to sha256. Otherwise set it false, including when no publisher checksum exists. A local hash, an HTTPS source URL, or a catalog's assertion alone cannot authenticate a publisher; retain the evidence in the desktop source record and label catalog claims as reported provenance. MOB-03 validates this evidence when exporting.

published_at and verified_at are optional timezone-aware date-times, because older and personal records can lack them. Preserve any known edition text when only a partial publication date is available; do not invent a full timestamp. Item details show source URL, license/attribution, edition, publication date and source-review date, with explicit unknown labels. Medical content retains publication/edition and emergency-use limitations; dated travel content retains its source-review/staleness warning. Unknown source dates remain visibly unknown and catalog export, indexing or copy verification never makes them current. Integrity is labeled separately as locally checked against the catalog, with publisher authentication reported only when supported by source evidence.

## Copies and integrity

Track absent, queued, copying, verifying, ready, failed and deleting states per content revision. Write to temporary phone storage and mark ready only after size/checksum verification. On restart reconcile metadata and stored files, remove orphan temporary data, and make retries idempotent.

Read/hash incrementally where possible. Avoid buffering entire movies in RAM. Do not promise resumability across sessions without stable source identity and tested seekable access. A safe initial retry can restart a partial copy after clearing its temporary data.

Before copying, show selected total bytes and estimated storage availability. Browser quota estimates are approximate. Report insufficient space before starting where possible, and handle quota errors during writes.

## Removal and conflicts

Remove from iPhone deletes the selected local content and associated disposable previews/index data. Preserve reading position unless the user also clears activity. Shared pack membership must not delete a file retained by another installed pack or individual pin. Show recoverable space after deduplication. Update metadata transactionally and recover incomplete deletion on next launch.

SSD source deletion is outside the baseline mobile actions. Edited documents exported from another app are reconciled after catalog refresh. When the same item ID has a new hash/revision, offer replacement or retention of the saved revision. Never silently overwrite a locally edited copy.

## Connection recovery

Distinguish catalog known, source selected, read successful, and copy ready. Physical attachment and browser access are separate states. Use successful reads to establish availability. On failure preserve UI location, explain the interruption, and offer reselection. Match the returned library_id before binding files. Record positions by library/item/revision.

A file picker can involve browser/OS staging. Measure temporary storage during selection, reads, sharing, and playback before claiming content remains entirely on the SSD.

## Accepted Maps integration — 2026-11-15

The future desktop map package root is `maps/`, with verified content in `packages/` and explicit-scan imports in `imports/`. Export only approved content using the existing per-root catalog boundary; do not expose staging files as ready content. Map package manifests are separate from the mobile catalog interchange schema; any mapping needs a versioned compatibility change.

Phone transfers are explicit and show bytes, destination, dependencies and available-space estimates. Verify all required assets before marking a map ready; handle interrupted copies, quota failure, eviction and version mismatch. Removing a phone package preserves SSD sources, shared dependencies and saved pins. Pins/routes are user data with explicit backup/export, not replaceable tile cache. See [package lifecycle](../maps/DATA_PACKAGES.md).
