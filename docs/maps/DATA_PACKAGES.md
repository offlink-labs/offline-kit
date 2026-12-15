# Map packages, storage and update contract

## Custom cutouts · Mac preview

A generated area has its own random area ID and UTC build date. Under `maps/imports/<id>/<edition>/`, region.pmtiles and manifest.json record the source URL and ETag, attribution, bounds, zoom, byte count and local SHA-256. A temporary directory is renamed only after validation. A verified managed copy is registered under `maps/packages/regions`. No downloaded area belongs in a release bundle. The Natural Earth public-domain search index is separately pinned by config/map-gazetteer.json and checked during packaging and archive verification.

**Status:** Lifecycle prototype implemented for review using a trusted application catalog; bounded Protomaps candidate archives are verified in temporary storage, while production package boundaries, redistribution clearance, object publication and full rendered-map acceptance remain pending. The Cloudflare R2 bucket and custom domain are configured but empty.

The current prototype supports coverage/zoom/storage/license previews, explicit consent, HTTPS transfer, byte-count and SHA-256 verification, PMTiles magic validation, staged activation, update and removal recovery, and isolated package paths. Synthetic failure tests and disposable real-data install/Range checks pass; the Atlanta, Valencia and Portugal candidates now visibly rendered in desktop Chrome from a temporary local catalog, though the headless viewer still has not reached its ready state. `config/map-package-catalog.json` intentionally contains no production packages: current extracts use rectangular candidate bounds and redistribution remains unreviewed. Cloudflare R2 bucket `offlinklabs-map-packages` is configured under `maps.offlinklabs.com`, but the bucket is empty and no stable archive URL is published. The existing `config/map-regions.json` remains the M4 GeoPackage registry and is not read or modified by MAP-02. See [MAP-02 evidence](../evidence/maps/map02/README.md); do not label candidate extracts as accepted regional coverage.

## Package types

- `global-basemap`: compact PMTiles overview at limited zoom (illustrative Protomaps worldwide z0–6 example ~60 MB; this is NOT a fixed product commitment).
- `regional-basemap`: PMTiles region with explicitly declared polygon/bbox, supported zoom range, feature schema and style compatibility.
- `gazetteer`: compact city/country names, aliases, language tags, administrative hierarchy and coordinates; independent of regional tiles.
- `places-index`: region-specific address/POI index, using SQLite FTS5 and a spatial index where needed; installed separately from regional tiles.
- `routing-graph`: profile-specific directed road/trail graph; independent from imagery/tiles.
- `terrain`: optional elevation/contours/hillshade.
- `saved-user-data`: pins/routes/annotations; never treated as cache and never removed by deleting tiles.

## Manifest fields (normative target)

`id`, `type`, `name`, `edition`, `schema_version`, `source_urls`, `source_snapshot_date`, `coverage_geometry_or_bbox`, `min_zoom`, `max_zoom`, `bytes`, `sha256`, `license`, `attribution`, `built_at`, `build_recipe`, `style_compatibility`, `dependencies`, `platform_capabilities`, `installed_state`, `verification_state`, `user_selected`. Unknown source/date/license means cannot auto-install.

### MAP-05 search package extension (target)

Search data uses the same consent, staging, hash verification, atomic activation, registry state and removal safety as map packages. A `gazetteer` or `places-index` manifest declares the common provenance and integrity fields below plus index schema/version, supported languages, content classes (city/country/address/POI), exact coverage, record count, search dependencies and the compatible reader version. A places index must identify its region and may depend on a verified regional package only when that relationship is required by its data or UI; a gazetteer remains usable with the global overview alone. The installed registry, not the supplied manifest, owns readiness and verification state.

Store indexes in confined managed paths under `maps/packages/`; never read an arbitrary path from a manifest. Verify SQLite format, expected tables/schema and integrity before registration, then open search databases read-only with bounded queries. Update an index without removing the last verified edition until the replacement passes validation. Removal of tiles does not delete independent search indexes or saved user places; any declared dependency becomes unavailable with an explicit status. Do not advertise address/POI coverage beyond the installed index's declared region. Final filename/layout, source licenses, index size limits and compatibility rules must be fixed and evidenced before MAP-05 acceptance.

The MAP-05 Lisbon prototype has a narrower local import path: a trusted, pinned catalog entry names exact SQLite hashes; an explicitly reviewed file under `maps/imports/places-index/` can be copied, verified and activated under `maps/packages/places-index/`, or removed with consent. The import is preserved. A pinned Lisbon v2 update keeps the previous edition and atomically selects the verified new file; rollback and read-only fallback recover from interrupted promotion or a corrupt new file. The shared local registry records regional search selections under the reserved `$places-index` key. Tile operations preserve that section and search operations preserve tile records. Existing tile-only registry files remain readable. Use the updated reader for a registry containing search selections. See [MAP-05 evidence](MAP_05.md).

## Lifecycle

States: available -> queued -> downloading -> verifying -> installed -> update_available; failures: paused, incomplete, corrupted, unavailable, incompatible. Expose disk requirement **before** download (download + staging + final + headroom), meaningful progress, last verified date, retry and removal. Use temporary files and atomic activation. Verify all dependencies are present; never label a half-downloaded file ready offline. Use the existing SSD `maps/` content root, outside Git: `maps/packages/` for verified installed versions, `maps/imports/` for user-provided files awaiting explicit scan, and `maps/staging/` for incomplete transfers. Preserve M4 `maps/raw/` and `maps/derived/` in place. These are target paths; this documentation update creates no content directories or migration.

## Packaging policies

- Minimal global overview bundled with desktop distribution once license/size checked; optional on iPhone.
- Detail by city/state/country, with optional lower detail than full street-level.
- No entire-world high-zoom package by default: a high-resolution planet may require ~120 GB or more depending on snapshot, schema and max zoom.
- Avoid promises of exact city sizes until generated. Benchmark Atlanta metro, Valencia region, Portugal from the same snapshot and build settings.
- Prefer reproducible pinned snapshots, make license and attribution explicit, and permit on-device imports with manifest validation.
- Removal must not remove shared glyphs/styles, global overview, or saved user locations.
- Updates are user initiated by default; optionally offer notifications with no background download until explicitly enabled.
- On phone, explicitly cap storage and explain cache/OS eviction risk; never silently duplicate the entire SSD.

## Test matrix

No network; partial range reads; mid-download interruption; checksum mismatch; power loss during replacement; corrupt import; duplicate package ID; cross-region overlap; zero available disk; removal while map open; license missing; update to incompatible tile schema; phone app termination/eviction; restoration from SSD.

## Discovery and ownership

Import discovery is user initiated through **Scan map imports**; no background filesystem watcher is part of the initial scope. Scanning inspects bounded files and manifests under `maps/imports/`, reports unsupported or invalid files, and requires confirmation before installation. Managed installs register after verification without requiring an import scan. Never delete an imported source as a side effect of scanning or removing its installed copy.

### MAP-03 user import and install contract

An import is a directory at `maps/imports/<id>/<edition>/` containing exactly
`manifest.json` and `region.pmtiles`. The scan is read-only and only examines
these fixed directory levels; it never follows symlinks or paths named by a
manifest. The JSON manifest uses the MAP-02 regional fields: `id`, `name`,
`edition`, `source_snapshot_date`, `bounds`, `min_zoom`, `max_zoom`, `bytes`,
`sha256`, `license`, `attribution`, and `build_recipe`. The directory names
must match the manifest ID and edition. The scanner checks field types and
bounds, the PMTiles v3 header, exact byte count, and SHA-256 before reporting
an import as valid. The manifest is untrusted metadata; it cannot supply a
filesystem path, installation state, or executable/build action.

The scan reports duplicate IDs against trusted catalog packages and installed
packages as conflicts. It is bounded to 256 candidate directories, 64 KiB per
manifest, and 10 GiB of total archive bytes per request. It does not create
`maps/imports/` when the folder is absent. Installing requires a separate
explicit consent action bound to the previewed SHA-256. The installer securely
reopens the import, copies it to staging while checking source identity and
digest, verifies it, then promotes and registers the managed copy. Imported
files remain untouched. A promoted but unregistered package can only be
adopted by retrying the explicit install after full verification. The verified
registry entry is the only way the local byte-range viewer endpoint will serve
an imported archive. Remove deletes the managed copy only, after consent.

This implementation is covered by synthetic lifecycle and failure-path
tests, plus a real PMTiles scan/install/range/remove exercise on the mounted
volume. Target-device, physical remount/mount-loss, performance and package
provenance acceptance remain open; see [MAP-03 evidence](../evidence/maps/map03/README.md).

Saved pins/routes/annotations belong to the user-data store, outside package/staging cleanup. A package manifest describes immutable content and dependencies; installed/verification/selection state belongs to the local registry and must not be trusted from an imported manifest. Shared dependency removal requires reference checks. The implementation schema must formalize this boundary before MAP-02 delivery.

MAP-01 must select and record the exact global source snapshot, tile schema, build/extraction recipe, tool versions, zoom range, hashes, asset licenses and attribution. MAP-02 does the same for Atlanta metro, Valencia region and Portugal. No production source, numeric size budget or redistribution clearance is established by accepting the direction.
