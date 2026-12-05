# UPI-01 — shared contracts and catalog bridge

Status: implemented for review, 2026-11-14. Owner: implementing PR author
(Codex working with the user). Baseline:
`a1f4ad28eb23ed24705920f67dc6d669fbd17a8f`, merged PR #30. The separate M8
branch is not part of that baseline or this change.

This slice delivers C-01–04 and C-07 contract foundations for UP-02–07,
UP-11 and UP-21. It does not close those end-to-end parity rows. Existing
desktop endpoints, CLI defaults, search/index formats and UI behavior remain
compatible. Mobile folder binding, catalog publication and device tests remain
MOB-03/MOB-01; production frontend integration requires its own slice review.

Related [SPEC stories](../SPEC.md#3-user-stories): U01 (catalog provenance),
U05 (integrity/authentication distinction), U06 (offline search), U07 (reindex
identity), U12 (frontend/service contracts) and U13 (device compatibility).

## Shared behavior

- [Schemas and pinned profile](../../schemas/product/README.md): catalog,
  identity, search request, action capability and operation v1. Python and
  browser TypeScript enforce required fields, bounds, dates, URIs, paths,
  duplicate IDs, pack references, publisher hash equality and terminal states.
- [Python adapters](../../src/offline_kit/product/domain.py) and
  [TypeScript adapters](../../packages/contracts/src/contracts.ts): Unicode
  13.0.0 NFKC/default-casefold metadata matching, intersecting filters, scalar
  ordering and snapshot pagination. A changed catalog or read capability
  invalidates continuation. Existing desktop FTS defaults are unchanged.
- Readiness separates locations, read authority, reader capability and copy
  integrity. Verified phone bytes can outlive lost SSD selection; deleting the
  phone copy does not invalidate a still-readable SSD source. Capability
  evidence must be rechecked by the eventual platform adapter at use time.
- Operations preserve byte progress only when actually measured in bytes.
  Legacy index record counts are not relabeled. Completed downloads/copies
  require explicit verification evidence; a legacy completed job alone is
  insufficient. Failed/cancelled states carry error/retry/recovery fields.
  Optional temporary paths are relative to an adapter-owned staging area and
  must name the owning operation. These fields describe cleanup; only the
  platform adapter can establish actual ownership and safely perform deletion.
  Unknown legacy errors map to `unknown`/`inspect`, never silent success.

The contracts contain no network calls, filesystem access in the browser,
framework dependency, remote schema resolution or automatic fallback service.
Schemas and synthetic fixture hashes are recorded in
[pins.json](../../schemas/product/pins.json). Regeneration is deliberate:

```bash
python3 scripts/generate_product_contracts.py --update-pins
python3 scripts/generate_product_contracts.py --check
make product-contract-check
```

Review schema/fixture changes before accepting new pins; a hash detects drift,
not correctness. The generator also rejects schema features outside the
implemented validator subset. No new Python/npm dependency is added.

## Explicit catalog bridge

[catalog_bridge.py](../../scripts/catalog_bridge.py) accepts an approved
SSD-relative root and explicitly selected indexed paths. It returns a JSON
envelope with `catalog` and `identities_persisted`; it does not write
`catalog.json` or enumerate a drive. For example, after selecting these paths:

```bash
# Read-only preview; new identities are provisional.
python3 scripts/catalog_bridge.py --root /Volumes/OFFLINE-KIT/offline-kit \
  --content-root knowledge --path knowledge/notes.txt

# Explicitly persist only the identity metadata and checkpoint.
python3 scripts/catalog_bridge.py --root /Volumes/OFFLINE-KIT/offline-kit \
  --content-root knowledge --path knowledge/notes.txt --write-identities
```

These examples were not run against the physical SSD. The root is the existing
OFFLINE-KIT workspace on a mounted drive. The CLI has no fake-mount override;
tests inject a temporary workspace guard. Only knowledge/maps/media/datasets
roots are eligible. Hidden/runtime/credential paths, unsafe relative paths,
symlinks, cross-filesystem files and mount changes are refused.

The bridge reads a bounded, pinned snapshot of the current SQLite catalog
(64 MiB maximum), then hashes each selected file in chunks. Stop indexing before
export: active WAL/journal snapshots are refused. It rejects SQL views/virtual
tables in place of the metadata table and disables SQL functions. It checks
file fingerprints during hashing and before identity publication. This is a
point-in-time export; consumers must verify bytes again before use/copy.

Registered items map registry IDs to `source_id`, never the index pack ID.
Current registry provenance, publication/source-verification timestamps,
license, edition and notice are preserved when known. Missing or stale registry
bindings require reconciliation/reindexing; they cannot silently become
personal files. `integrity_verified_at` records the current local byte check.
Publisher verification requires the registry checksum, current bytes and
recorded matching download evidence. File hashing alone cannot authenticate a
publisher. Personal files have no invented source/license. MIME/category mapping
is conservative and deterministic; it is not proof of reader/codec support.

## Durable identity, migration and recovery

`metadata/product/identities.json` stores a UUID per approved root and per logical
item, root/path bindings, content hashes and revisions. It is outside the
rebuildable index and ignored by Git. Registered identity keys use registry IDs;
personal keys use exact paths. Reindexing/SQLite row changes preserve IDs.
Changed bytes increment item revision; each persisted export increments library
revision. Separate roots stay separate. Hashes never merge document identities.

All bridge writers lock the workspace directory. Publication uses same-directory
temporary files, fsync and atomic rename, rechecking mount/directory identity.
`identities.previous.json` stores the previous valid generation (the initial
generation on first creation). A failure before current-file replacement leaves
the last current file intact. An interrupted first publication leaves a
checkpoint and requires explicit recovery. Empty, corrupt or future-version
current metadata, or a missing current file with a surviving checkpoint, fails
closed. The bridge never silently resets these IDs or automatically restores an
older generation.

The existing metadata backup now includes exactly these two files in addition
to its existing categories. Private UI memory and content remain excluded.
Existing backups without identity metadata still restore; they cannot recover
identities they never contained. Backups containing the new category require
this recovery tool or newer. Do not use an older tool that rejects the category.

Recovery procedure:

1. Stop bridge writers and preserve the damaged files for inspection.
2. Verify an existing metadata backup and restore it to a separate recovery
   target using the existing recovery commands. Validate the identity JSON with
   `validate('identity', value)` before using it. A valid checkpoint can also be
   inspected as a recovery candidate; it may be one generation behind.
3. Compare root/item bindings and revisions with any distributed catalogs.
   Explicitly restore the chosen identity generation in a maintenance action,
   then re-export/reverify selected sources. An older restore may require
   revision reconciliation; do not claim automatic continuity.

If both identity files and backups are lost, distributed catalogs must be used
in an explicit reconciliation workflow before continuing an established
library. A wholly absent store is indistinguishable from first use. Ambiguous
personal-file moves are refused when a missing prior path has matching bytes;
there is no automatic move/rename reconciliation UI in this slice. Root moves
and intentional identity retirement also require future explicit tooling.

Rollback: stop using the additive bridge/adapters. Existing desktop behavior
needs no database rollback. Preserve identity metadata and its backups for
future exports; deleting them can break cross-device identity. This change does
not migrate positions/bookmarks or alter retention/runtime settings.

## Validation and limits

See the [validation record](evidence/upi01.json) for exact commands, runtime
versions and observed results. The conformance command compiles the browser
module and compares both adapters on shared golden cases plus a real fake-SSD
bridge export and pagination continuation. Frontend CI runs it after the locked
frontend build. Python tests exercise the existing desktop index/FTS, backup
restore, corrupt/missing metadata, interrupted publication, unsafe paths,
mount changes, source mutation and verification failures.

These are synthetic/local tests, not physical iPhone/Android acceptance,
disconnect testing, browser storage persistence evidence or a claim of product
parity. No content download, physical SSD mutation, new software installation,
LAN exposure or runtime tuning is part of this slice. The only new third-party
data is the pinned Unicode transformation and its fetched license; provenance
and license are recorded beside the schemas. Review this slice before UPI-02 or
the next mobile milestone starts.
