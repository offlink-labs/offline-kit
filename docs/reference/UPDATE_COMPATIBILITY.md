# Update compatibility

Use the [recovery guide](../RECOVERY.md#upgrade-or-reverse-an-alpha4-upgrade) for commands. This reference records the implementation reviewed for #18 and the acceptance work still open in #47–#49. The signed Beta engine and migration matrix are exercised with disposable fixtures; no production installation or released archive transition is qualified.

## Versions the code checks

| Boundary | Observed version and check |
| --- | --- |
| Alpha.4 folder upgrade | `config/alpha4-upgrade.json` lists the exact starting file hashes. Missing or modified baseline files, conflicting additions and unmatched backup or upgrade markers stop preparation. This is a file baseline, not a general release-version parser. |
| Packaged workspace | `kit.json` requires integer `format_version`, `min_reader_version` and `min_writer_version`, each equal to `1`. Setup rejects other values before initialization. New workspaces record `created_app_version: mac-01.2-development`; that label does not identify a qualified release archive. |
| Runtime paths | `Paths` accepts layout version `1` and checks workspace identity when handing work to child processes. |
| Content catalog | Catalog schema `3` has a separate minimum reader version check. Legacy catalog conversion does not establish application or UI database compatibility. |
| UI memory | SQLite `user_version` 0 upgrades to 1 through one additive transaction. Existing records and settings remain; a bounded header check rejects versions above 1 and negative versions before SQLite opens the database. Reopening version 1 does not repeat migration. Other private stores and arbitrary database downgrades still need their own compatibility policy. |

UI state uses SQLite's DELETE journal mode. Before opening it, the app checks for nonempty or unsafe `state.sqlite-wal`, `state.sqlite-shm` and `state.sqlite-journal` files. If any are present, opening stops with a recovery message. Keep the database and companion files together; deleting a journal can discard committed or recoverable changes. Recovery needs a compatible tool or a verified backup that actually includes UI state. The standard metadata backup excludes private UI state.

These checks cover a stopped store and the app's serialized connections. They do not protect against a separate process replacing files between the check and SQLite opening them. Automatic recovery of an unknown database version, hostile concurrent writers and arbitrary schema downgrades remain unsupported.

The Alpha.5 release notes describe the helper **inside the verified Alpha.5 archive**. The current development copy of `upgrade_alpha4.py` includes later additions and announces **Alpha.6 RC1**. Its filename and `.alpha4-backup` suffix do not identify the destination release. Record the archive digest and inspect the helper supplied with that archive. Current development tests do not retroactively qualify older archive bytes.

Only the recorded Alpha.4 baseline is eligible for the legacy helper. The Beta fixture matrix below implements two later transitions; direct Alpha.4-to-Beta, unknown versions and arbitrary downgrades are rejected. These fixtures do not qualify the released Alpha.4 or Alpha.5 archives.

## What must survive

The [data ownership inventory](DATA_OWNERSHIP.md) remains the source for individual paths and lifecycle rules.

| Data class | Current Alpha.4 helper behavior and limit |
| --- | --- |
| Shipped application files | Replaces listed files in a sibling clone; preserves the original folder for reversal. Candidate hashes are compared after copying. The helper itself does not authenticate a release package. |
| Models, packs, sources and projects | Clones files in the installation folder and compares retained-data hashes before switching. Files outside that folder are outside this operation. |
| Indexes and receipts | Preserves existing bytes. Successful hash comparison does not prove search behavior or a future schema migration. |
| Settings, saved history, reading state and music edits | Preserves workspace-local files, including private UI state. Cleanup on later app startup still follows each store's retention rules. |
| Host/browser state and live credentials | Outside the folder-copy guarantee. Sessions must be recreated; this helper does not migrate host accounts or browser state. |
| Packaged interface and handbook | Copies the candidate trees and verifies their file hashes. The staged folder also retains the prior trees. User edits inside these packaged trees are outside the retained-data comparison. |

## Space, retention and reversal

Preparation calculates a conservative additional-space budget: the full logical installation copy, replacement files and packaged trees, with each file rounded to 4 KiB, plus a 256 MiB reserve. It checks available space before cloning and prints the budget. This avoids assuming APFS clone savings; it is not a measurement of APFS allocation or a guarantee against another process filling the drive. Peak-space and elapsed-time measurements remain open.

There is no automatic expiry for the adjacent backup. Keep it until an explicit cleanup decision. It shares the installation's drive and provides no protection against drive loss. A repeated upgrade recognizes a matching completed update by its marker, paired folder identities, shipped-file hashes and packaged-tree hashes. It does not copy or swap again. Unmatched or partial state stops for inspection; automatic resumption is not implemented.

Before reversal, the helper checks the prior shipped-file baseline and compares the old interface and handbook with the retained `.alpha4` copies. Missing, linked or different copies block reversal even with `--retain-upgraded-copy`. This detects differences between redundant copies; identical corruption in both copies and publisher authentication remain outside the check. Reversal swaps the folders back. The current development helper blocks it when retained data changed unless `--retain-upgraded-copy` is selected. Later edits then remain in the adjacent upgraded copy; they are not merged into the older workspace. No arbitrary database downgrade is supported. Metadata backup remains the default. Explicit schema 2 workspace backup also preserves selected content, models, indexes and private state; follow the recovery guide for its exclusions and acknowledgement before restoring.

<a id="recommended-beta-publisher-trust-policy"></a>

## Adopted Beta publisher trust policy

Adopted for #18/#47 on 17 December 2026. The maintained TUF client and transactional updater are implemented for disposable fixtures. Tests generate ephemeral signing keys; no production trust root, signing keys or custodian enrollment is active.

Use The Update Framework (TUF) through a maintained client implementation, with one Beta channel and no target delegations initially. TUF defines signed root, targets, snapshot and timestamp metadata, including version and expiry checks that address rollback, freeze and inconsistent metadata. Keep that verification ahead of extraction and workspace writes. [TUF specification](https://theupdateframework.github.io/specification/v1.0.37/).

The adopted thresholds and maximum metadata lifetimes are:

| Role | Proposed authority and lifetime |
| --- | --- |
| Root | Two of three offline Ed25519 keys, held under separate custody. Expire after 365 days; rehearse rotation at least 30 days before expiry. Private root signing keys never enter CI or the application. |
| Targets | Two of three separately held offline release keys. Expire after 90 days. Both signers review the exact package and inventory digests and existing acceptance review ID. Separate key sets from root. |
| Snapshot | One dedicated automation key; 30-day expiry. It can bind an already authorized set of target metadata, not authorize new package contents. |
| Timestamp | One separate automation key; seven-day expiry, refreshed daily when the channel is operating. A failed refresh blocks new updates after expiry. |

GitHub publishing remains restricted to `arelis-offlink`. Possession of that account or a CI token alone must not authorize package contents. Distinct key files held by one person do not constitute independent custody. Until the custodians and verification keys are established and the release is qualified, production updater enrollment remains disabled. Fixture keys do not establish independent custody.

Bootstrap the client with a reviewed root bundled in the installer. Publish its fingerprint through an independently controlled channel, and record verification during enrollment. Never accept a replacement trust root solely because it arrived with an update. Follow TUF's sequential, threshold-verified root rotation; revoke a compromised release key through that process. If the root threshold is lost or compromised, require a separately authenticated replacement installer. These choices use TUF's separated signing roles and key-recovery model. [TUF roles](https://theupdateframework.io/docs/metadata/) and [security model](https://theupdateframework.io/docs/security/).

Signed target metadata must bind package identity, channel, version, archive SHA-256 and length, inventory SHA-256, source revision, a monotonic release sequence, supported platform, minimum updater version, supported app/data transitions and the exact acceptance review ID. Use versioned target names and consistent snapshots. Verify the package inventory against independently scanned archive bytes; a matching checksum or inventory alone does not authenticate a publisher. Only a qualifying exact-artifact acceptance record may reach release signing.

Preserve trusted metadata versions, the accepted release sequence and a last-seen time outside application rollback copies. Ordinary updates must advance the release sequence. Reject stale versions, invalid signatures, unsupported roots, expiry and a clock earlier than the last trusted time. Never reset trust state to make an old package install. A local clock cannot prove fresh time against a hostile host administrator; document that limit. Explicit rollback may select a retained, previously verified installation, but must not lower the updater's trusted metadata versions or automatically downgrade private-data schemas.

Offline import carries the archive, inventory, complete required metadata and root updates. Apply the same checks without network access. Expired metadata blocks a new installation and asks for a fresh signed update set; the installed kit continues working offline. A disconnected client cannot know about revocations it has not received. Do not add an “ignore signature or expiry” switch. A first installation still needs a trustworthy clock and authenticated bootstrap root.

For build provenance, recommend GitHub artifact attestations bound to the exact repository ID, workflow and source revision. Preserve the verification bundle and trusted-root material for offline review; verify the repository ID as well as its name. GitHub documents that offline name matching alone cannot establish current repository ownership. Check private-repository availability before choosing this service. Automated provenance verification supplies evidence to the existing exact-artifact decision; it adds no separate human approval step and does not replace publisher authorization. [GitHub offline attestation verification](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline).

Before enabling updates, require automated rejection tests for tampered archives/inventories, wrong channel or platform, insufficient signatures, unknown keys, stale metadata, missing snapshot members, expired metadata, backwards clocks, root rotation and interrupted trust-state persistence. Rehearse key loss and revocation with disposable keys. Physical trials and independent acceptance stay open.

## Fixture implementation and transition matrix

The [migration matrix](../../config/update-migrations.json) is executable policy,
not a qualification claim. Both transitions use flat layout 1 and remain marked
`release_qualified: false`.

| From | To | Implemented fixture behavior |
| --- | --- | --- |
| `v0.1.0-alpha.5` | `v0.1.0-beta.1` | UI schema 0 or 1 becomes 1. Additive migration runs only in the staged copy. Existing rows, including expired, deleted and pending records, retain their values. No retention cleanup runs. |
| `v0.1.0-beta.1` | `v0.1.0-beta.2` | UI schema 1 and selected workspace files remain byte-for-byte unchanged. |

The inspector checks supported database shapes and versions before mutation:
catalog user version 0, Library projection 2, Music catalog 3 and private Music 1.
Unknown tables, altered table constraints, indexes or trigger definitions,
unsupported transitions, live journals, hard-linked private state and the wrong
staging directory stop the operation. Database inspection is
bounded to 64 MiB per database. Existing UI rows are compared by counts and
digests; newly added tables must be empty. A repeated migration does not rewrite
already migrated data. These limits are narrower than support for arbitrary
existing installations.

The updater verifies signed local metadata and archive/inventory bytes before
staging. Authenticated root rotations, metadata and the clock floor remain saved
when a package is refused; a refusal must not restore a revoked signing key. The
accepted release sequence advances only after package compatibility checks.
Expanded tar bytes, including PAX headers and trailing data, have a separate
bound before extraction. It copies the stopped fixture, replaces only the closed application
allowlist, migrates the copy, verifies it, and atomically exchanges the directories.
The original and later edits remain in retained sibling copies. Trust state and
transaction records live beside `kit`, outside the exchanged folders. They bind
public metadata, the release sequence/time floor, descriptor and acceptance
review ID, inventories and migration verification. Rollback does not lower those
trust values or merge later edits. Partial stages can be abandoned without
removing staged bytes; ready or switched transactions can resume after interruption.

Workspace `config/`, including local updater configuration and
`config/update-migrations.json`, is preserved outside application replacement.
The reviewed migration policy is loaded from the external updater installation;
the preserved workspace copy never selects the migration rules. An archive that
claims those paths is rejected. The fixture engine requires a
closed regular-file tree: linked files, including symlinked virtual environments,
are unsupported. There is no production apply CLI or automatic updater activation.

Use the [hash-locked optional dependencies](../../requirements-updater.txt) in an
isolated test environment. The maintained cryptographic dependency has wheels for
Linux and Apple Silicon macOS; Intel macOS updater execution is unsupported.
Baseline Intel CI remains separate. Exact inspected artifacts and publisher
licenses are recorded in the [wheel review](../third-party/updater-wheel-review.json)
and [notices](../third-party/updater-NOTICES.txt).

```sh
python3 scripts/rehearse_beta_update.py --report /tmp/beta-updater.json
```

The command creates temporary fixtures and disposable keys. It exercises both
transitions, rollback without trust rollback, and interruption after directory
exchange followed by resume. Its report cannot approve a release or enroll a
production key. The [transaction tests](../../tests/updater/test_beta_update.py) and
[trust tests](../../tests/updater/test_update_trust.py) cover the engine with
[disposable signing fixtures](../../tests/updater/update_fixtures.py).
[Migration tests](../../tests/test_update_migrations.py) also reopen selected
private settings, history, music records, installed packs, receipts and catalog search.

## Evidence still required

[Disposable interruption tests](../../tests/test_upgrade_failures.py) exercise lock contention, partial clone/copy failures, interruption before switching, retained-data corruption, concurrent edits, changed or missing volume identity, unsafe/corrupt packaged trees, insufficient computed space and repeated-update behavior. Copying, hashes and locking run locally; APFS operations and volume observations are simulated. [Existing upgrade tests](../../tests/test_alpha5_upgrade.py) also cover reversal with later edits.

#47 now has fixture-verified trust, staging, a closed migration matrix and reopen checks. Production enrollment, exact released-archive compatibility and supported-installation qualification remain open. #48 has synthetic durable-phase interruption and resume tests; physical USB/SSD disconnect trials and real-host relaunch qualification remain open.

The [10,000-document/20 GiB recovery rehearsal](../evidence/release-quality/2026-12-17/workspace-recovery-large.json) passed on one host filesystem, including measured time/space and matching restored inventories. It did not establish separate-drive recovery or physical removal. #49 still needs that physical qualification and exact-release verification of every promised data class. Attach the tested revision, archive digest, reviewer and results before declaring a transition supported.
