# Maintain catalogs, installations and receipts

Use a disposable copy when changing catalog formats. Keep the original catalog, receipts and content until validation succeeds. The bundled registry can remain v2 while the shared loader normalizes it to v3 in memory.

## Files and API

The schema is `schemas/content/catalog-v3.schema.json`. The shared loader in `src/offline_kit/content_catalog.py` validates local data without fetching remote schemas. Pack and document identities use ID and edition; assets use ID and version. A published status field alone does not authenticate a publisher.

## Migration

Preview migration without writing files.

```sh
make content-manifest-migrate MANIFEST_TARGET_VERSION=3
```

Choose an unused output path for a separate copy, then validate it.

```sh
python3 scripts/manifest.py migrate --input config/library-packs.json --target-version 3 --output /private/tmp/library-packs.v3.json
python3 scripts/manifest.py validate --input /private/tmp/library-packs.v3.json
```

An existing output is refused. In-place migration requires `--backup` and refuses an existing versioned backup. The default target remains v2 for compatibility. Validate references, editions, attribution and actual assets before publishing. Migration preserves unknown metadata as unknown.

### Add or migrate a legacy source

For v2, each source needs a unique `id`, pack, connector, direct HTTPS
`source_url`, SSD-relative destination, `max_bytes`, `refresh_days`, source page
and license/attribution. Include estimated bytes and a publisher-verified
`publisher_sha256` only when independently checked. Do not add unauthorized or
protected sources. Kiwix needs an exact edition, archive URL, storage cap and
`kiwix_native` policy. Travel records need an official source and verification
date; medical sources retain their publisher edition warning. Review rights for
the intended jurisdiction before adding a book.

```sh
make content-manifest-validate
make content-manifest-migrate MANIFEST=/path/to/v1-library-packs.json
```

The second command previews v2 conversion. Add `OUTPUT=/path/to/library-packs.v2.json`
for a separate file. The v3 commands above serve a different target schema.
Keep unknown publisher hashes and dates unknown. The [catalog contract](content-catalog-v3.reference.md)
retains exact identity, attribution and migration-field rules.

## Install a saved plan

Planning is local. Saving a plan creates an immutable record; installation can download its selected assets.

```sh
python3 scripts/content.py plan --pack programming --json
python3 scripts/content.py plan --pack programming --save-plan
```

Read the saved plan ID and its storage allowance. Substitute that ID when installing or retrying.

```sh
python3 scripts/content.py install --plan-id PLAN_ID --max-gb 2
```

For a specific catalog, use `--catalog`. Resolve multiple editions with `--edition` and one `--pack`. `--skip-optional` omits optional documents. Kiwix downloads also require `--enable-kiwix-download`. A printed but unsaved plan ID cannot be resumed. Saved-plan retries do not need
the original registry file. The equivalent low-level command is
`python3 scripts/library.py download --plan-id PLAN_ID --max-bytes 2000000000`.
Python callers can choose representations with
`build_plan(..., choices={"document-id@edition": [index]})`, then save the
validated plan. The UI does not provide those representation controls.

A required-file failure prevents activation. An optional failure can leave verified required files available with a partial receipt and non-success result. Retry the same saved plan to reuse verified bytes. Do not edit receipts or objects to force success.

## Storage and commit point

| Workspace path | Purpose |
| --- | --- |
| runtime/content/plans | Frozen catalog and selection |
| runtime/content/staging and transfers | Download bytes and checkpoints |
| runtime/content/objects | Verified bytes keyed by digest |
| runtime/content/receipts | Installation record and SOURCES credits |
| runtime/content/operations | Retry and publication state |
| runtime/content/registry.json | Active editions |
| runtime/content/index.json | Indexing status |

Registry replacement commits installation after receipts are written. Compatibility paths are published afterward. A pending projection requires installation recovery from verified objects. Indexing alone cannot restore missing projected files or retry downloads. Preserve original files, receipts and historical objects. Automatic garbage collection is not provided.

## Recover interrupted installation

Keep the saved plan, receipt, original files and verified objects. Retry the same
saved plan using the installation command above. A `projection_pending` operation
recovers compatibility paths from the active receipt and verified objects without
another transfer. This also covers a crash after registry commit but before the
journal update. A newer active receipt prevents an older recovery from overwriting
it. Optional missing downloads are a separate retry case and may need networking.

Do not start a fresh update cycle to resume an old plan. Completed update plans
are idempotent; a fresh update command creates a new cycle. Modified or conflicting
files are preserved, so inspect the reported conflict rather than deleting data
or editing a receipt. The [receipt contract](content-installation-receipts.reference.md)
records locks, budgets, storage paths and the commit boundary.

## Recover indexing

```sh
make index
make index-verify
```

The indexer verifies installed bytes against their receipt before extracting text. Changed or missing files cannot supply the previous installed text. Unsupported formats can remain metadata-only.

For forced extraction, use `python3 scripts/index.py rebuild` from a provisioned workspace. This preserves surviving file IDs and rebuilds derived projections. It does not download content or repair structural database corruption. Preserve the retained migration backup before investigating corruption.

The first receipt-table migration creates `index/catalog.before-receipts-<timestamp>.sqlite`. A failed scan retains the prior index. **Retry Library indexing** resumes local indexing after a restart. Installation recovery and indexing recovery have separate state.

### Restore a retained catalog or UI bundle

If the database is structurally corrupt, stop all writers and retain the current
database before restoring a verified, compatible SQLite backup. A forced rebuild
repairs derived rows; it cannot repair structural corruption. Keep content,
receipts and Library transfer state unchanged. Reopen with the compatible code,
run the index and verification commands above, and check a known passage and
citation before accepting recovery.

For a UI-only reversal, stop its loopback service, preserve the current bundle,
restore the reviewed saved UI bundle and restart with the same compatible isolated
runtime. Database restoration is a separate decision. Use [release rollback](../RELEASE_ROLLBACK.md)
for code/data compatibility review. Preserve original copies until checks pass.

## Verify attribution and citations

Installed titles, editions, credits and membership come from frozen receipts. The current catalog supplies discovery metadata for uninstalled content. To inspect catalog metadata explicitly, run `python3 scripts/ai.py ask 'catalog: Python' --json`. For a document claim, compare the answer with its installed passage and receipt.

Index dates describe processing. They do not establish publication or verification dates. Source changes require renewed checks and affected-question tests.

## Specialist contracts and validation

The [catalog reference](content-catalog-v3.reference.md), [receipt reference](content-installation-receipts.reference.md), [index reference](content-library-indexing.reference.md) and [citation reference](content-ai-provenance.reference.md) retain exact schemas, limits, API shapes and dated evidence. Run the content catalog, plan, install, index and provenance tests on temporary fixtures before deployment. [Contributor checks](../contributing.md) cover the shared workflow.

<a id="identity-and-representation"></a>

<a id="phase-1-validation-evidence"></a>
