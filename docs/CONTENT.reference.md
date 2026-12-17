# Content contracts and historical checks

Use [command-line workflows](../TECHNICAL_GUIDE.md) for content, translation,
Kiwix and geographic commands. Use [catalog maintenance](knowledge/content-catalog-v3.md)
for source definitions, migration and recovery. This page retains parser/storage
contracts and dated observations; it is not an installation procedure.

<a id="quick-start"></a>
<a id="profiles"></a>
<a id="incremental-refresh"></a>
<a id="installed-packs-and-indexing-recovery"></a>
<a id="local-translation-and-cited-answers-m5"></a>
<a id="additional-sources"></a>
<a id="safety-and-future-enhancements"></a>
<a id="testing"></a>
<a id="local-indexing-m2"></a>
<a id="kiwix-zim-sources-m3"></a>
<a id="maps-and-travel-records-m4"></a>

## Recorded Kiwix smoke check

The first pinned smoke edition is Simple English Wiktionary nopic, `2026-10`.
It is 31.4 MB locally under `knowledge/kiwix/`; its archive is locally hashed
but has no publisher checksum. Kiwix 3.18.0 has been installed on the Mac and
the archive was opened and searched locally while disconnected. This remains
native Kiwix search; SQLite does not index ZIM article text.

## Accepted future map packages — 2026-11-15

The existing `maps` and `travel` profiles above still acquire raw OSM inputs for M4; they do not install PMTiles or the future viewer. The accepted [Maps package contract](maps/DATA_PACKAGES.md) adds a global overview, optional regional PMTiles, local glyph/style/sprite dependencies, and separate gazetteer, places, routing and terrain packages.

Target storage stays under `maps/`: verified versions in `packages/`, explicit-scan imports in `imports/`, incomplete transfers in `staging/`. Existing `raw/` and `derived/` data stays in place. Manifests retain source/snapshot, recipe, bytes, hash, licenses, coverage, zoom and compatibility; local registry state records verification and installation. Updates stage and verify before activation; removal preserves shared assets and user pins. No production map source or package size is approved by this documentation update.

## Content-processing security limits

ZIP and PDF parsing runs in a separate process per changed file. Encrypted,
unsupported, malformed, timed-out, and over-budget content receives an explicit
parse status without aborting valid catalog updates. Actual filesystem/database
errors still roll back the scan. Limits are 128 MiB compressed ZIP input, the
existing 512,000-byte PDF input cap, 16 MiB extracted UTF-8 text, 5 CPU seconds
(6-second hard kill), and a 10-second wall timeout per file. Linux enforces a
512 MiB address-space/heap ceiling. macOS supervises a 512 MiB resident-memory
budget at approximately 50 ms intervals; brief overshoot between samples is
possible. This is resource isolation, not a filesystem or network sandbox.

Downloads pin each destination directory with no-follow descriptors through
staging, hashing and atomic publication. Parent replacements fail closed. Git
operations reject symlinked ancestors and foreign filesystem directories, and
recheck paths before each Git subprocess; CLI mutations also require the
expected mounted workspace. Git path checks are not an OS sandbox against a
concurrent same-user filesystem attacker.

Existing downloads are rehashed before reuse, including HTTP 304 responses.
Recorded/publisher hash mismatches preserve the existing file and report ERROR;
recovery requires a reviewed restoration through the [catalog guide](knowledge/content-catalog-v3.md#recover-indexing). Files without a prior hash acquire a local
integrity baseline, never publisher authentication. Local rehashing does not
advance the upstream freshness timestamp.

## Subject categories

See [Subject categories](knowledge/subject-categories.md) for the shared subject
folders, content-dependent Library visibility, and download completion flow.

Receipt-backed installed-pack browsing and recoverable indexing are documented in
[`knowledge/content-library-indexing.md`](knowledge/content-library-indexing.md).
Existing file browsing and CLI commands remain supported.

## Related records

- [deployment record](knowledge/download-tab-deployment.md)
- [phase-4 deployment](knowledge/content-ai-provenance.md)
- [saved plans and installation recovery](knowledge/content-installation-receipts.md)
- [Bergamot migration specification](M5_BERGAMOT_MIGRATION_SPEC.md)
- [source freshness review](SOURCE_FRESHNESS_REVIEW.md)
