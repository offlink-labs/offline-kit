# Content installation plans and receipts — phase 2

Implemented locally on 2026-11-25. Acquisition now uses the shared v3 model while
preserving v1/v2 registries, profile IDs, existing CLI commands, legacy file paths,
and the Library/Downloads subject-category work. The shipped registry remains v2.

## Implemented behavior

`content_plans.py` resolves exact pack editions and document representations into
an immutable JSON plan. The plan ID hashes its complete catalog snapshot, selected
editions, optional selection, representations, operation mode, and transfer/storage
budgets. Validation reconstructs the plan and rejects modified derived fields.
Planning remains offline and read-only unless explicitly saved.

`content_install.py` stores plans, transfer checkpoints, immutable content copies,
installation receipts, attribution exports, and active editions on the SSD. The
existing downloader performs actual transfers with its TLS, bounded streaming,
conditional request, checksum, and safe Range-resume behavior. The installer never
reloads the source registry while executing a saved plan.

A required-file failure prevents activation. Optional failures produce a partial
receipt and a non-success CLI/job result, while making verified required files
available. Retrying the same plan reuses verified files and retries missing ones.
An optional shared asset becomes required when any selected document requires it.
Alternate formats require an explicit representation choice; the default chooses
the primary representation and all parts. Shared assets are transferred once, and
separate records with the same pinned digest reuse the same verified object.

Catalog release, pack edition, and asset version identities cannot be redefined
against recorded installations. Legacy sources with mutable URLs remain supported:
new explicit update cycles can discover different bytes, but every receipt records
and retains the exact installed digest. Legacy metadata-derived edition labels
are not claims that the publisher version was independently authenticated.

## Storage and commit point

All installer mutations take a nonblocking process lock under `runtime/content/`.
Paths are confined using pinned no-follow directory descriptors and the existing
workspace/mount guard. Source-provided URLs never determine a local filename.
Native v3 acquisition requires exact asset bytes and SHA-256; legacy records may
retain unknown publisher hashes and sizes, with verification claims kept separate.

| Location relative to the workspace | Purpose |
| --- | --- |
| `runtime/content/plans/<plan-id>.json` | Immutable catalog snapshot and resolved plan |
| `runtime/content/staging/<plan-id>/<asset-key>/payload[.part]` | Owned transfer staging and resume data |
| `runtime/content/transfers/<plan-id>.json` | Downloader checkpoints and HTTP validators |
| `runtime/content/objects/<sha256>/payload` | Verified immutable bytes, shared by matching content |
| `runtime/content/receipts/<receipt-id>/receipt.json` | Frozen editions, document mappings, outcomes, hashes and attribution |
| Same receipt directory: `SOURCES.json`, `SOURCES.md` | Machine-readable and readable offline credits, including incomplete-document status |
| `runtime/content/operations/<plan-id>.json` | Durable operation state and retry/recovery information |
| `runtime/content/registry.json` | Active pack editions, receipt history and verified-object lookup |
| `runtime/content/index.json` | Durable indexing lifecycle state added in phase 3 |
| `index/library-state.json` | Existing status API compatibility view |

The atomic registry replacement is the installation commit point. Receipts and
credits are written first. After activation, verified objects are copied to the
legacy destination paths and the legacy download-state file is refreshed. Native
v3 assets receive locally determined paths under `knowledge/packs/`.

If compatibility publication is interrupted, the operation records
`projection_pending`. Recovery uses the active receipt and verified objects, with
no network transfer. It also handles a crash between committing the registry and
updating the operation journal. A newer active receipt prevents obsolete recovery
from overwriting it. Completed update plans are idempotent; a fresh update command
creates a new refresh cycle. Historical receipts and byte snapshots are retained.

Existing files are adopted without moving or deleting them. Their bytes are
rehash-checked against any recorded digest, then copied into immutable storage so
later updates cannot destroy the old version. User-modified or untracked conflicting
destinations are preserved rather than silently overwritten. Installed receipts
are checked against their saved plans before recovery or publication.

The conservative storage allowance includes staging, immutable copies, compatibility
copies, and a 100 MB free-space reserve. Existing content stays in place, so this
phase uses additional storage. Successful staging and historical objects are
retained; reference-aware cleanup/removal is deferred. They live outside the normal
Library scan roots, avoiding duplicate indexed staging content.

## CLI usage

All existing list, plan, install, update, status, and verify commands remain valid.
Normal plans do not save files. Existing `content.py` installs pass the frozen plan
through stdin to `library.py`; the worker saves it before transferring.

Inspect and explicitly save a plan:

```sh
python3 scripts/content.py plan --pack programming --json
python3 scripts/content.py plan --pack programming --save-plan
```

Install or resume that exact saved plan:

```sh
python3 scripts/content.py install --plan-id <plan-id> --max-gb 2
# Equivalent low-level entry point:
python3 scripts/library.py download --plan-id <plan-id> --max-bytes 2000000000
```

A plan printed without `--save-plan` must first be saved or executed before its ID
can be used for recovery. Saved-plan retries need no source registry file. Kiwix
still requires `--enable-kiwix-download`; transfer caps remain enforced per attempt.

Use `--catalog /path/to/catalog-v3.json` for an explicitly selected local catalog,
`--edition <edition>` with one `--pack` to resolve multiple editions, and
`--skip-optional` to omit optional documents. Python callers can supply representation
indexes through `build_plan(..., choices={"document-id@edition": [index]})` and save
that validated plan. The existing UI does not yet provide representation controls.
CLI indexing remains explicit (`make index`).

## Web compatibility

`GET /api/packs` derives its old pack/asset shape from the shared catalog and adds
`plan_id` and `storage_bytes`. Downloads retains its existing layout and category
refresh flow while submitting the displayed plan ID and showing the storage
allowance. If that plan changed before confirmation, the API returns 409 and asks
for a new review. Older clients omitting `plan_id` remain supported: their snapshot
is frozen at submission time.

The job worker receives only a saved plan ID and the confirmed limits. It reports
progress from the operation journal and returns the receipt ID and installation
state when available. Existing confirmation, CSRF, origin, single-job and Kiwix
checks remain in place. Read-only authenticated endpoints expose saved records:

- `GET /api/content/plans/<plan-id>`
- `GET /api/content/receipts/<receipt-id>`

Partial and publication-pending jobs have specific recovery messages. Existing UI
indexing runs after fully successful jobs. Phase 3 now consumes active receipts,
commits their Library projection, and clears `index_pending` after that commit.
Library and Downloads expose local-only indexing retries after page/server restarts,
including for active partial installations. Installation publication recovery and
indexing retry are separate: an index run does not restore missing projected files
or retry an optional download.

`GET /api/library/packs` exposes installed documents and their frozen attribution,
independently of the current catalog. See the
[Library/indexing lifecycle](content-library-indexing.md) for status, migration,
backup, rebuild, and recovery behavior. The browser download picker still needs an
unambiguous edition per pack; use CLI `--edition` for multi-edition catalogs. The
bundled registry remains v2. The updated code is now
[deployed locally](download-tab-deployment.md); validation started no real downloads.

## Validation and limits

Fixture coverage includes frozen-plan tamper detection; exact-edition and format
selection; shared-file reuse; required/optional failures; budget and storage gates;
legacy state adoption; digest/size mismatch; interruption and validated Range resume;
crashes before/after activation and between file publication and state persistence;
completed-update idempotency; offline restart; changed destination preservation;
immutable edition enforcement; and independently readable attribution exports.

The offline UI production build ran in a disposable source copy at
`/private/tmp/content-phase2-ui-ig5tjf7m`, using the verified build driver and existing
local dependency cache. The live UI bundle was not replaced. The phase-1 Makefile
change only adds the migration target-version argument; its existing build-policy
binding was updated after reviewing that diff. The policy's advisory scope,
restrictions, expiry, dependency pins and executable probes were unchanged.

185 targeted Python tests passed (179 catalog, installer, CLI, index, web and
build-guard checks plus 6 localhost HTTP tests). Shell syntax, read-only setup and
starter-content plans, manifest validation, and `git diff --check` also passed.
The full repository suite was not run.

Both mocked browser suites passed: download completion/index retry/remount and
subject visibility/import refresh. The download suite additionally checks that the
reviewed plan ID is submitted. HTTP regression tests used localhost-only synthetic
responses. No real content was downloaded, no live index was updated, and no app
restart, publication, runtime tuning or dependency installation was performed on
the live workspace. Dependencies for the isolated build were restored from cache.

Catalog signing/remote refresh remains phase 5; no JSON status field is treated as
an authenticated signature. Native edition-aware Library/AI retrieval and active
version filtering remain phases 3–4. This phase retains all original content and
historical receipts; it does not add automatic garbage collection.
