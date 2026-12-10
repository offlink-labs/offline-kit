# OFFLINE-KIT Content Pipeline

Content packs use a versioned JSON catalog, immutable download plans, and local
installation receipts on top of the existing `scripts/library.py` downloader.
It keeps all downloaded data **on the SSD** and keeps GitHub focused on code and manifests.

## Quick start

From the root of the cloned repository on your SSD:

```bash
git pull --ff-only origin main
make content-list
make content-plan PROFILE=starter
make content-install PROFILE=starter
make content-verify PROFILE=starter
make content-status PROFILE=starter
make index
make search Q="emergency"
```

Do not run the install command until you've reviewed the plan. Plan and list have no network calls and download nothing.

### Profiles

| Profile | Default assets | Approximate first-download transfer |
|---|---|---|
| `starter` | Python 3.12 HTML ZIP; WHO/ICRC Basic Emergency Care PDF; FEMA supply checklist PDF; a public-domain Project Gutenberg text | About 60 MB |
| `travel` | Medical, emergency, and raw OSM extracts for Georgia, New York City, London, Valencia, and Lisbon | Roughly 900 MB; requires explicit larger budget |
| `maps` | Five reviewed raw OSM regional/city extracts: Georgia, New York City, London, Valencia, and Lisbon | Roughly 900 MB; requires explicit larger budget |

Actual sizes and source availability can change. The script reports estimates and conservatively enforces configured per-file upper bounds. It will not download a pack whose configured upper bound exceeds `MAX_GB`.

```bash
make content-plan PROFILE=maps
make content-install PROFILE=maps MAX_GB=2
```

To download only one pack (overriding profiles):

```bash
make content-plan PACK_OVERRIDE=maps-es-valencia
make content-install PACK_OVERRIDE=maps-es-valencia MAX_GB=0.5
make content-verify PACK_OVERRIDE=maps-es-valencia
```

The original v1.2 commands still work:

```bash
make library-list
make library-plan PACK=programming
make library-download PACK=programming
make library-update PACK=programming
```

### Incremental refresh

```bash
make content-update PROFILE=starter
make index
```

The existing downloader records SHA-256 hashes, supports partial download resumption when an HTTP server supports byte ranges, avoids redownloading fresh existing files, and can use ETags for conditional refresh. Source hashes are locally recorded unless an independent trusted `sha256` value is added to the manifest. That protects against accidental corruption but does **not** authenticate a publisher's download.

`content-status` is read-only and offline-safe. It reports each selected asset's
lifecycle state, local presence, recorded size, verification level, freshness,
and the last redacted error. Interrupted downloads retain a `.part` file only
when it can be safely resumed with a matching HTTP validator; a changed or
unverifiable remote response is restarted instead of being appended.

Source packages are not executed by the downloader. ZIP and PDF files stay as
downloaded. Bounded ZIP text indexing does not require manual unpacking; run
`make index` after CLI installation. Unsupported or over-budget content remains
visible with its extraction status.

The SQLite catalog indexes bounded plaintext, Markdown, HTML, safe ZIP text members, and PDFs when the SSD-local `pypdf` adapter is installed. ZIM archives use native Kiwix search and are not extracted into SQLite; OSM PBF maps and other unsupported binary files remain filename/metadata-only.

## Installed packs and indexing recovery

Phases 1–3 are committed locally in `29486bf`; the bundled registry remains v2.
The implementation was tested with synthetic content and an isolated UI build.
The updated app was subsequently deployed locally; see the
[deployment record](knowledge/download-tab-deployment.md). That phase did not rebuild the live index; the later
[phase-4 deployment](knowledge/content-ai-provenance.md) performed an authorized reindex.

In the updated UI, Library's **Installed packs** section lists receipt-backed
documents with a pack filter, document search, credits, and extraction status.
Pack counts count documents; existing subject categories count indexed files.
One ZIP may therefore count as one file and several documents. Catalog metadata
changes do not relabel the installed editions or their credits.

Successful UI downloads trigger indexing. CLI installation still requires
`make index`. After a restart or failed index run, **Retry Library indexing** in
Library or Downloads uses the files already present; it does not download them
again. Missing files, failed optional downloads, and unavailable text extraction
are shown explicitly. Index retry does not repair an interrupted installation's
file publication; use saved-plan recovery for that case.

For a forced local re-extraction while preserving surviving file IDs:

```bash
python3 scripts/index.py rebuild
```

The first receipt-table migration of an existing SQLite catalog saves a backup at
`index/catalog.before-receipts-<timestamp>.sqlite`. Backups are retained. Neither
index command performs network transfers. The [phase-4 implementation](knowledge/content-ai-provenance.md) connects AI
retrieval and citations to these mappings, now deployed locally with the existing library reindexed.

See [catalog schema and migration](knowledge/content-catalog-v3.md),
[saved plans and installation recovery](knowledge/content-installation-receipts.md),
and [Library/indexing details](knowledge/content-library-indexing.md).

## Local translation and cited answers (M5)

M5 is deliberately opt-in. It does not download language packages, embedding
models, Python libraries, or Ollama models. The Argos adapter remains the
configured default while Bergamot's integration and target-M1 acceptance are
pending. The candidate Bergamot runtime supports only reviewed English↔Spanish
models. Its Node runtime, package, and hash-verified model assets must already
be staged locally; `make translation-prepare-runtime` verifies and extracts
the staged npm archive and applies a hash-pinned CommonJS worker shim. It does
not download anything. See the [Bergamot migration specification](M5_BERGAMOT_MIGRATION_SPEC.md).
To opt into the candidate for local evaluation, set `translation.runtime` to
`bergamot` in `config/ai.json` after preparing the Node runtime, package, and
models. Keep `argostranslate` configured until the target-M1 acceptance gate
and review of both directions are complete.

For the existing Argos path, put reviewed `.argosmodel` assets under
`models/argos/` and install them into an SSD-local Argos runtime before using
translation. Use the status command before translating:

```bash
make translation-status
make translate FROM=en TO=es Q='Local documentation only'
```

Bergamot users can opt into a pair-specific JSON glossary. Store personal
glossaries below the ignored `models/translation/glossaries/` directory and
pass one with `GLOSSARY=...`. Entries match source words or phrases, longest
phrase first, without matching inside a larger word. The adapter protects each
match during translation and restores the reviewed target wording; if Bergamot
changes or drops a protected marker, the translation fails closed. The CLI
reports which entries matched. Glossaries are explicit: for example, use
`banco que está frente al parque` → `bank across from the park` when the
financial-bank meaning is intended. Do not add a global `banco` → `bank` rule
if the same glossary may be used for park benches.

Example glossary:

```json
{
  "schema_version": 1,
  "pairs": {
    "es-en": [
      {"source": "banco que está frente al parque", "target": "bank across from the park"},
      {"source": "autobús para", "target": "bus stops"},
      {"source": "en el Hotel Alameda", "target": "at Hotel Alameda"}
    ]
  }
}
```

Use it with:

```bash
make translate FROM=es TO=en GLOSSARY=models/translation/glossaries/travel.json Q='Por favor, deja el paquete junto al banco que está frente al parque.'
```

Glossaries are supported by Bergamot only. They do not add model prompts or
automatic sense detection; the glossary author chooses the intended term and
scope. Keep entries phrase-specific when a source word is ambiguous. Each file
is limited to 1 MB and 50 entries per direction; each source/target phrase is
limited to 256 UTF-8 bytes.

Semantic indexing requires an explicitly pinned local sentence-transformers
model. Add a reviewed entry to `semantic.models` in `config/ai.json`, keep the
model below `models/embeddings/`, and include an `offline-kit-model.json` pin
manifest with its `id`, `version`, SHA-256, and SSD-relative asset path. The
adapter loads models with `local_files_only=True`; a missing package, model, or
hash mismatch fails without a network fallback.

```bash
make semantic-status
make semantic-build MODEL=your-pinned-model-id
make semantic-search MODEL=your-pinned-model-id Q='offline catalog'
```

`make ask Q='question'` retrieves eligible local FTS sources first, refuses when
there is no suitable source within the configured catalog and known verification age limits, and sends only bounded excerpts to
`127.0.0.1:11435`. It returns the catalog paths, page markers where available,
versions, and source URLs used as citations. The maximum context and output are
configured in `config/ai.json` for an 8 GB M1. It rejects LAN and hosted Ollama
endpoints. Run `make ai-evaluate` after indexing representative content; its
20 cases include negative, stale, and contradictory-source checks.

The source manifest may include timezone-aware `published_at` and `verified_at`
timestamps. These are separate from `indexed_at`, which only records when the
local catalog processed the file. RAG rejects a source whose known verification
date exceeds its configured age limit and labels sources with unknown verification
dates in citations. Existing registry entries have no independently reviewed
verification dates; indexing them does not establish source currency. Rebuild an
older semantic index after catalog changes or this release's fingerprint-format
update.

Graphify remains disabled by default. Before enabling it for any code or
document subset, run a selective local trial and record `scope`, document count,
FTS recall, graph recall, and peak memory in a JSON report. `make
graph-benchmark REPORT=/path/to/report.json` permits adoption only when that
trial is selective, within the reviewed document/memory limits, and improves
recall by the configured threshold. It cannot authorize broad graph indexing.

### Additional sources

`config/library-packs.json` supports schema v2, which defines pack metadata
separately from source records. Validate it before committing changes:

```bash
make content-manifest-validate
```

Existing schema-v1 registries remain readable. To preview their deterministic
v2 conversion without changing a file, run:

```bash
make content-manifest-migrate MANIFEST=/path/to/v1-library-packs.json
```

To write a separate migrated file, add `OUTPUT=/path/to/library-packs.v2.json`.
In-place migration is available only through `scripts/manifest.py ... --backup`;
it writes a `.v1.bak` copy before atomically replacing the original.

Each v2 source has:

- Unique `id`, a `pack`, `connector`, direct HTTPS `source_url`, and
  SSD-relative `destination`
- Per-file byte ceiling `max_bytes`
- `refresh_days` and ideally `estimated_bytes`
- Source page, license/attribution notes and optional **publisher-verified** `publisher_sha256`

Do not point the downloader at paywalled/DRM-protected or unauthorized materials. The `wikipedia`, `translation`, `global-info` and `media` packs are currently placeholders requiring selection or additional adapters. Choose Kiwix archives through https://library.kiwix.org/ and record the exact archive URL/version before downloading large files. For emergency contact records, attach source and last verification date, and refresh before travel.

## Safety and future enhancements

- All installs are explicit; there is no daemon or automatic large-content download.
- Keep substantial free space on the SSD; downloads can need temporary `.part` files during transfer.
- Raw OSM `.osm.pbf` extracts are **not** ready-to-use navigation maps. They need a compatible GIS or conversion pipeline.
- ZIP archives are searched only through bounded, safe text members; other archives and unsupported binary formats are not automatically full-text searchable.
- Metadata for every source (including size, checksum, license, collection timestamp) should eventually be exported into the searchable catalog.
- Next adapters: a map viewer, pack dry-run including HEAD metadata, upstream signature/checksum checks, and scheduled offline-safe retries. M4 already provides curated dated travel/emergency records and local map place/bounding-box lookup.
- The kit runs on the Mac, not on a remote server. GitHub stores the manifest and code only; the content is downloaded directly to your SSD.

### Testing

## Local indexing (M2)

`make index` indexes bounded plaintext, Markdown, HTML, safe ZIP text members,
and PDFs when the SSD-local `pypdf` adapter is installed. PDFs that are
encrypted or malformed are reported honestly rather than treated as searchable.
Archives with traversal paths, symlinks, excessive members, or excessive
expanded size are rejected. `make index-verify` rechecks recorded local hashes.
Search supports source/type/date filters and JSON output through `index.py`.
Catalog rows retain their hash verification time. The `chunks` table records
text offsets and an archive-member or PDF-page locator, allowing a caller to
inspect the relationship between an archive and its searchable text without
extracting files to disk.

## Kiwix ZIM sources (M3)

Kiwix sources are opt-in and use native Kiwix search; ZIM archives are not
silently extracted into the SQLite catalog. A concrete source must pin its
edition, URL, license, storage cap, and `kiwix_native` index policy. Generic
content installs refuse Kiwix transfers unless explicitly enabled.

The first pinned smoke edition is Simple English Wiktionary nopic, `2026-10`.
It is 31.4 MB locally under `knowledge/kiwix/`; its archive is locally hashed
but has no publisher checksum. Kiwix 3.18.0 has been installed on the Mac and
the archive was opened and searched locally while disconnected. This remains
native Kiwix search; SQLite does not index ZIM article text.

Use these local-only commands to inspect the reader and archive, or open the
pinned ZIM. `kiwix-open` uses macOS `open` only after checking that both the
reader and local archive exist; it never downloads content.

```bash
make kiwix-status
make kiwix-open
```

For Kiwix archives downloaded in the Kiwix app, open OFFLINE-KIT's Library in
the local browser UI, choose **Add Kiwix archives**, and select one or more
`.zim` files from your Mac. The UI copies each to `knowledge/kiwix/` on the SSD,
refuses to overwrite existing filenames, and reports local SHA-256 values. After
the selected files finish copying, it automatically reindexes once; the archives
then appear as metadata in the library and can be opened with the installed
Kiwix reader. ZIM article text continues to use Kiwix's search rather than
OFFLINE-KIT's SQLite search.

Download placeholders can declare `hide_when_content_at` folders in the pack
registry. A placeholder is hidden from the Download tab when a non-empty local
file is found in one of those folders; the content remains available in the
Library. For example, a Kiwix ZIM under `knowledge/kiwix/` hides the empty
Wikipedia download placeholder. Removing the last local file makes it visible
again after the Download page reloads.

The Library's **Delete from SSD** action requires confirmation and is limited to
files under `knowledge/`, `maps/`, and `datasets/`. It protects every
registered pack file, all project/repository files, and the product's code and
configuration. The library index refreshes after a successful deletion.

To download the pinned ZIM, review its plan first. Its 50 MB cap is below the
default 2 GB allowance, but the transfer is still disabled unless both the
Kiwix pack and opt-in flag are supplied:

```bash
make content-plan PACK_OVERRIDE=wikipedia
make content-install PACK_OVERRIDE=wikipedia KIWIX_ENABLE=1
```

`docs/offline-kit-proposed-content-packs.csv` is the curation backlog. Its
unverified candidates stay out of the automated manifest until each exact URL,
edition/date, license, size cap, and (where available) publisher hash are
reviewed. The five M4 map rows are implemented exceptions: their reviewed
sources, limits, and storage paths are in `config/library-packs.json`; their
download/conversion hashes are in `config/map-regions.json`. Medical imports
are restricted to official WHO/ICRC publications and must retain a publisher
edition/date warning. Travel entries must store an official source and
verification date. Books must be public domain in the intended jurisdiction.

## Maps and travel records (M4)

The M4 workflow keeps raw PBFs and derived GeoPackages in ignored `maps/`
folders. After a reviewed source is installed, convert and query it locally:

```bash
make maps-regions
make maps-convert REGION=us-new-york-city
make maps-query REGION=us-new-york-city Q=Manhattan
make maps-bbox REGION=uk-london WEST=-0.2 SOUTH=51.4 EAST=-0.1 NORTH=51.6
make travel-query COUNTRY=ES CITY=Valencia
make travel-status
```

`maps-query` and `maps-bbox` do not contact a network service. Their JSON
output includes region/source/hash provenance and ODbL attribution. The
GeoPackage is a local place lookup, not turn-by-turn navigation. Travel output
is dated and not real-time; it excludes expired records and says when to
refresh. The [source freshness review](SOURCE_FRESHNESS_REVIEW.md) records the
medical/travel evidence and the limits of this source check. See
`M4_ACCEPTANCE.md` for the recorded local acceptance evidence.

```bash
python3 -m unittest discover -s tests -v
```

The tests are no-network local unit checks for content planning and limits; live downloads still need testing on your Mac.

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
review and restore it explicitly. Files without a prior hash acquire a local
integrity baseline, never publisher authentication. Local rehashing does not
advance the upstream freshness timestamp.

## Subject categories

See [Subject categories](knowledge/subject-categories.md) for the shared subject
folders, content-dependent Library visibility, and download completion flow.

Receipt-backed installed-pack browsing and recoverable indexing are documented in
[`knowledge/content-library-indexing.md`](knowledge/content-library-indexing.md).
Existing file browsing and CLI commands remain supported.
