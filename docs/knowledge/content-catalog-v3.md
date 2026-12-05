# Content catalog v3 — phase 1

Implemented 2026-11-25; phases 1–3 are committed locally in `29486bf`.
[Acquisition and receipts](content-installation-receipts.md) and
[Library/index integration](content-library-indexing.md) now use this shared model.
This phase supplies the JSON contract, pure shared loader, deterministic legacy
migration, and synthetic fixtures.

The bundled `config/library-packs.json` remains v2 and is normalized in memory;
no live registry conversion was performed. The updated app has since been
[deployed locally](download-tab-deployment.md). Explicit v3 catalogs are
supported. The browser download picker still requires an unambiguous pack edition:
use CLI `--edition` selection for catalogs containing multiple editions of a pack.
Catalog publication and rollout remain later phases.

## Files and API

- `schemas/content/catalog-v3.schema.json`: JSON Schema 2020-12 structural contract.
- `src/offline_kit/content_catalog.py`: `load_catalog(path)`,
  `migrate_catalog(data)`, and `validate_catalog(data)` return independent v3
  dictionaries or raise `CatalogError` (a `ManifestError` subclass).
- `src/offline_kit/content_manifest_legacy.py`: existing v1/v2 normalization,
  retained behind the historical `scripts/manifest.py` imports.
- `tests/fixtures/content/`: synthetic v1/v2 sources, expected migrated v3, and a
  multi-document example. URLs use `example.invalid`; hashes and review statements
  are fixture data, not verified real content.

Loading is offline and read-only. There is no third-party runtime dependency. The
loader uses only the bundled schema, never a schema URL supplied by a catalog.
It supports the schema's documented subset, with additional semantic checks for
references, paths, mirrors, attribution, compatibility, and publication readiness.
Limits include 8 MiB JSON, nesting depth 24, bounded arrays/strings, no duplicate
JSON keys, and integer numeric fields. A development test cross-checks fixtures
with `jsonschema` when that optional package is already available.

## Identity and representation

Pack and document records are keyed by `(id, edition)`; assets by `(id, version)`.
A pack lists exact document editions with required/optional membership. Documents
contain representations referencing exact asset versions. A representation can be
primary, an alternate format, or one part of a document. Multiple documents can
reference distinct safe members of one ZIP. Multiple packs can reference the same
document. A pack cannot select conflicting editions of the same document.

Unknown archive contents remain a collection record. ZIM still requires native
Kiwix indexing policy; no article extraction or new reader support is implied.

Credits, license, required attribution, modification notes, and rights review
belong to document editions. Every asset must be referenced by an attributed
record. A mirror or a download URL differing from the original source URL requires
reviewed redistribution permission for every document using that asset. These
checks validate declared metadata, not the correctness of a legal assessment.

Release status is `draft`, `local_legacy`, or `published`. Published records require
publication time, exact asset bytes and SHA-256, and reviewed document license and
attribution. A publisher checksum additionally needs evidence and must agree with
the release digest when supplied. A `published` status is not a verified signature;
remote release authentication is phase 5. Reader capability version is currently 1,
separate from schema version 3; newer minimum reader requirements are rejected.

## Migration

Preview v3 without changing files:

```sh
make content-manifest-migrate MANIFEST_TARGET_VERSION=3
```

Write a separate output, then validate it:

```sh
python3 scripts/manifest.py migrate \
  --input config/library-packs.json --target-version 3 \
  --output /private/tmp/library-packs.v3.json
python3 scripts/manifest.py validate --input /private/tmp/library-packs.v3.json
```

Existing migration commands default to v2 for CLI compatibility. Validation accepts
v1, v2, and v3. Existing `load_manifest` callers still receive v2 and reject v3;
new callers use `load_catalog` to read any supported version as v3.

Conversion is deterministic and preserves source and pack IDs, source URLs,
license text, notices, timestamps, edition/version labels, size estimates/caps,
refresh periods, connector/index policies, enable flags, manual URLs, placeholder
folders, and legacy destinations. Profiles continue referencing the same pack IDs.
Legacy values lacking verified titles use the source ID as a visibly marked
`legacy_identifier`; no author, summary, attribution statement, exact byte count,
or release digest is invented. Existing publisher checksums are retained with
unknown evidence, not upgraded into verified publisher claims.

Migrated catalogs have `local_legacy` status. Release and edition identifiers are
derived from canonical legacy metadata hashes, not from file bytes. Local path
aliases are migration metadata and cannot be included in published assets. New
managed installation locations and installed receipts are implemented in
[phase 2](content-installation-receipts.md).

Writes refuse an existing separate output. In-place migration requires `--backup`
and creates a `.v1.bak` or `.v2.bak` without overwriting any existing backup; symlink
outputs are rejected. The implementation checks exercised in-place conversion only on disposable
copies; the live registry has not been converted. Atomic output publication uses a temporary file in the output directory;
separate output creation also refuses races that would overwrite another file.

## Phase 1 validation evidence

These results describe the original schema slice. Follow-on UI and indexing
checks are recorded in the [phase 3 delivery notes](content-library-indexing.md).

All checks used local code and temporary fixture storage; no real pack download,
live index mutation, runtime configuration change, or deployment was performed.

| Suite | Result |
| --- | --- |
| New catalog contract, migration, CLI, and independent schema checks | 20 passed |
| Existing manifest | 9 passed |
| Existing content planning/delegation | 7 passed |
| Existing downloader safety | 35 passed |
| Existing downloader HTTP fixture | 6 passed |
| Existing indexing | 28 passed |
| Existing web API, including current subject/category changes | 33 passed |

Tests ran with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests
-p '<suite filename>' -v`. The HTTP suite required permission to bind its localhost
fixture port, after the default sandbox blocked binding. It fetched only synthetic
localhost content. The full repository suite and frontend build were not run;
this phase changes neither UI code nor its contracts. See the
[implementation plan](versioned-content-catalog-plan.md) for later phases.

`bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`,
`make content-manifest-validate`, and `git diff --check` also passed.
