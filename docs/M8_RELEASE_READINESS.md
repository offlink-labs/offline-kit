# M8 release readiness — 2026-11-14

## Closeout update — 2026-11-16

Current M8 acceptance remains open. The latest fresh reviewed OR-plus-vector
holdout reached 6/8 exact anchors; the candidate was rejected and no Chat
answers were generated. Current-tree local validation passed 466 tests, shell
syntax, read-only setup/content plans and whitespace checks; see
[closeout validation](evidence/m8/closeout-validation-2026-11-16.json). A fresh
13-file / 297,672-byte backup was verified and restored to a disposable SSD
directory; every source, backup and restore hash matched and restored modes
matched. See [aggregate backup evidence](evidence/m8/closeout-backup-2026-11-16.json).

All three hosted workflows passed on private PR #38 at head
`b2fcce7c02e78591fc99c26e107add28b5844796`; run IDs and links are included in
the [closeout validation record](evidence/m8/closeout-validation-2026-11-16.json).
The head contains documentation and aggregate evidence only. The seven-day
target-M1 trial is still unrun. Do not tag or describe M8 as accepted until the
retrieval and M1 acceptance gates pass.

M8 remains an unreleased private candidate. The accepted baseline is `v1.3.0`;
no new version or tag is assigned. [Candidate notes](releases/M8_CANDIDATE.md)
describe the delivered changes without claiming answer-quality acceptance.
Runtime settings and the default model remain unchanged.

## Executed release checks

The [aggregate evidence](evidence/m8/release-readiness.json) records a fresh
online OSV lookup at **2026-11-15 00:22:48 UTC** (November 14 locally), required
shell/read-only plans, release guard and disposable rollback. All completed
successfully on the development M5. The lookup checked **217 registry queries**
and returned **two reviewed tool matches, zero blocking matches**. It retained
the raw-match classifications and current expiring policy; it did not claim
that the two dependencies had been patched.

The corrected shell checks each exited zero:

```sh
bash -n bootstrap.sh
bash -n scripts/eject_offline.sh
bash -n scripts/serve_ui_offline.sh
bash -n scripts/ssd_mount.sh
```

The earlier multi-file `bash -n` invocation parsed only `bootstrap.sh`; the
remaining file arguments became positional parameters. Its coverage claim is
superseded by these four individual runs, with script hashes in the evidence.
`make plan`, `make content-plan PROFILE=starter` and
`python scripts/check_release.py --root .` also exited zero. The release guard
checked 349 source files, 231 dependency/data records and three font notices
with no issues. Those local commands and rollback ran under macOS
`sandbox-exec` with `deny network*`; only the explicitly online advisory lookup
used external networking. Initial restricted-tool attempts could not establish
networking/nested sandbox execution; authorized retries completed the checks.

Rollback passed from candidate base
`04ddbc0f29703b7d5a8f3478f30f514686010204` plus tracked working-tree changes to
accepted `v1.3.0` commit `b6e4349b421d68e45c086d4390db20b25df0f1e3`.
The exact 37-file candidate snapshot digest is
`f74046d60897f2860eec3d639e3a2a816cbf81163f2bb518c4cad196cad4d8da`;
individual source hashes are retained in the evidence. Baseline → candidate →
rollback preserved two catalog sources, settings and cited history with
**2 → 4 → 6 messages**, with chat/history `no-store` in all phases. Catalog
hash verification passed, corrupt source snapshots were rejected, and original
synthetic source/configuration/metadata stayed unchanged. This was an
in-process synthetic rehearsal, not a live application downgrade or M1 test.

The full local suite passed **367 tests in 41.212 seconds**, with zero failures,
errors or skips, using Python 3.12.16 on macOS under OS network denial. Its
machine-readable result and log digests are saved in the aggregate evidence.
The coordinating run used `python -B scripts/run_ci_tests.py --report
/private/tmp/m8-closeout-ci.json` under `sandbox-exec` network denial. Its
source manifest was captured during execution, not before it; every recorded
file still matches after completion. This is a mid-run identity check, not a
claim that a pre-run snapshot was taken.
The advisory fix is committed as
`5ba91fcd281b47856b5287dbe304babf7d9bf7c5` and pushed in
private PR #29.
All 37 recorded candidate source hashes still match after that commit.
Hosted CI is tracked separately. Subsequent source changes require comparing
the recorded hashes and rerunning affected checks; the earlier base commit
alone does not identify the tested working-tree snapshot.

## Dependency and CI maintenance

The new WordNet noun-data record exposed a CI defect: both dependency inventory
and applicability review treated every operational record as an npm/PyPI
package. `scripts/audit_dependencies.py` now excludes only the exact reviewed
WordNet 3.0 noun-data record, after checking its confined license notice against
the reviewed SHA-256. Unknown ecosystems, changed fields, missing/modified
notices and escaping notice paths still fail closed. Registry packages continue
through OSV; data exclusion is explicit in the audit report scope. This is not
a security assessment of arbitrary lexical data or downloaded code.

Local verification on the development M5:

```sh
cd /Volumes/OFFLINE-KIT/offline-kit
/private/tmp/offline-kit-release-ci/venv/bin/python -m unittest discover -s tests -p test_dependency_audit.py -v
/private/tmp/offline-kit-release-ci/venv/bin/python scripts/check_release.py --root .
```

The targeted suite passed **21 tests in 0.158 seconds**. Tests use temporary
fixtures and mocked networking, including successful review with WordNet,
continued blocking of a new advisory, and rejection in both processing paths.
The release guard passed with **231 dependency/data records**, three font
notices and no issues. A read-only inventory produced **217 registry queries**;
an offline policy validation passed. Those initial local checks did not contact
OSV. The subsequent explicit online lookup is recorded above; hosted checks on
the final candidate remain separate.

The npm applicability review was recorded **2026-11-13** and expires
**2026-12-13**. All five bound input hashes, the staged npm 11.21.2 archive hash
and reachability-evidence hash still match. The frontend lock, Python CI lock
and both provisioning manifests are unchanged from `v1.3.0`. WordNet adds data
and a license record, not a registry dependency upgrade.

The existing glob `GHSA-3g3m-2fjr-6pw4` and minimatch
`GHSA-g3hv-75wg-m249` matches remain visible as reviewed unreachable for the
exact npm build commands. They are not patched or generally waived. Repeat
the applicability investigation before expiry or whenever bound inputs,
tool artifacts or affected behavior change; do not merely extend the date.

Before accepting the final candidate head:

- Run the full isolated local suite and required shell/read-only plan checks.
- Require private PR checks for Linux/macOS offline fixtures, frontend build,
  release/license guard, rollback fixture and a fresh online advisory lookup.
  Linux permits only the three documented macOS-specific skips; macOS permits
  none. Record the exact tested SHA and check URLs.
- Resolve CI failures on the candidate branch and rerun affected checks.
  Locked hosted build downloads are distinct from proof of offline runtime.
- Review the final source diff for secrets/private data and license changes.
  Keep model weights, downloaded source text and private raw answers out of Git.

The explicit online audit command, for the authorized release operator, is:

```sh
cd /Volumes/OFFLINE-KIT/offline-kit
m8_audit_dir=$(mktemp -d /private/tmp/offline-kit-m8-audit.XXXXXX)
/private/tmp/offline-kit-release-ci/venv/bin/python scripts/audit_dependencies.py \
  --root . --online --policy config/dependency-advisory-review.json \
  --output "$m8_audit_dir/advisories.json"
```

It transmits public registry package names/versions to OSV, not local content.
Hosted CI/remote publication results belong in the final execution record;
the successful local online lookup does not claim hosted CI has passed.

## Refreshed backup and restore

The 2026-11-14 refresh is at
`~/OfflineKitBackups/offline-kit-m8-progress-2026-11-14-191543`, restored into
`/Volumes/OFFLINE-KIT/offline-kit-m8-restore-2026-11-14-191543`.
All **16 files / 142,665 bytes** matched source, backup and restore hashes;
restored file modes matched. Verification also passed after restoration.
Source and production catalog stayed unchanged. Execution denied network
access at the OS level. Internal backup and external source volumes reported
FileVault encryption and are different filesystems. Backup files are mode
0600 and backup/restore roots 0700.

The backup manifest SHA-256 is
`10dc2f4919e3e3547975b5d902ab242aa485f757e2277ec8db1c4e2e7df48e3e`.
Only aggregate evidence is suitable for source control; private manifest
entries and restored files are not release attachments.

The standard snapshot contains `config/`, `projects/` except generated
environments/caches, and `index/library-state.json`. It preserves ordinary
file modes, not ownership, ACLs, extended attributes or directory modes.
Project repositories may contain private files, credentials and Git history;
this is a private recovery snapshot, not an export package. Linked-worktree
pointer files do not copy an external Git object store.

It excludes toolkit source, downloaded library content, models, installers,
derived catalogs, UI conversations, top-level runtime/logs, and generated
project caches/environments. In particular, **neither**
`models/lexical/wordnet-3.0` **nor**
`installers/wordnet/WNdb-3.0.tar.gz` is included. The archive is retained on the
SSD, but this project/configuration backup does not provide a second copy of
it. Preserve this archive separately before claiming a complete offline asset
backup. Its recorded local identity is 10,518,425 bytes and SHA-256
`658b1ba191f5f98c2e9bae3e25c186013158f30ef779f191d2a44e5d25046dc8`;
this is not a publisher-supplied authenticity digest. The staged noun files
total 20,086,935 bytes; exact hashes and provenance are in
[concept-retrieval evidence](evidence/m8/concept-retrieval.json).

Restaging from the retained local archive requires no download:

```sh
cd /Volumes/OFFLINE-KIT/offline-kit
/private/tmp/offline-kit-release-ci/venv/bin/python scripts/stage_lexicon.py \
  installers/wordnet/WNdb-3.0.tar.gz --workspace .
```

The helper validates the archive/members and refuses unsafe destinations;
already verified staged files are retained. Preserve model manifests/blobs
and original content separately if their offline reconstruction is required.

For a future refresh after configuration or project changes, verify encryption
and mounted-volume identity again, use new destinations, and retain old
snapshots. These commands do not overwrite the current backup or live source:

```sh
cd /Volumes/OFFLINE-KIT/offline-kit
m8_backup_stamp=$(date -u +%Y%m%dT%H%M%SZ)
m8_backup="$HOME/OfflineKitBackups/offline-kit-m8-progress-$m8_backup_stamp"
m8_restore="/Volumes/OFFLINE-KIT/offline-kit-m8-restore-$m8_backup_stamp"
/private/tmp/offline-kit-release-ci/venv/bin/python scripts/recovery.py create --root . --backup "$m8_backup"
/private/tmp/offline-kit-release-ci/venv/bin/python scripts/recovery.py verify --backup "$m8_backup"
/private/tmp/offline-kit-release-ci/venv/bin/python scripts/recovery.py restore --backup "$m8_backup" --target "$m8_restore"
```

The CLI refuses existing destinations and requires the backup filesystem to
differ from the SSD. Compare source/snapshot/restore hashes and restored modes
privately; publish only aggregate results.

## Rollback and acceptance

Use a disposable fixture to check rollback against the accepted baseline:

```sh
cd /Volumes/OFFLINE-KIT/offline-kit
m8_rollback_dir=$(mktemp -d /private/tmp/offline-kit-m8-rollback.XXXXXX)
m8_baseline=$(git rev-parse 'v1.3.0^{commit}')
/private/tmp/offline-kit-release-ci/venv/bin/python scripts/validate_release_rollback.py \
  --root . --baseline "$m8_baseline" --report "$m8_rollback_dir/report.json"
```

Run against the final tracked candidate: the harness snapshots tracked working
files and omits untracked helpers. It uses synthetic state and does not activate
old code against the live SSD. Confirm citation/history/settings/no-store
preservation and catalog reconstruction; retain exact baseline/candidate
identities. This does not validate model-format or host-tool rollback.

Release acceptance still requires the synthesis-quality gate, human source and
answer review, target-M1 response/memory/swap evidence, and seven actual M1 trial
days. Do not count development-M5 timings or fixture runs as M1 days. Preserve
the M7 warning-pressure/629.13 MiB swap caveat unless new evidence supports a
different conclusion. Assign a version/tag and finalize private release notes
only after the acceptance evidence is complete.

## Final review follow-up

[Final validation](evidence/m8/final-validation.json) records 374 passing tests
after the edition-coverage fix, four individual shell checks, read-only plans,
the release guard and a fresh disposable rollback. Dependency inputs and policy
are unchanged from the successful online audit. The final hosted candidate SHA
must pass checks before integration; M8 acceptance remains blocked by the
[candidate and fresh-question failures](M8_ADDITIONAL_CANDIDATE_RESULTS.md).

[Hosted validation](evidence/m8/hosted-validation.json) confirms all eight
push/PR jobs passed for implementation head `daee260b82f1e8363e9720656094cdc3c3ea777c`: Linux/macOS
offline checks, frontend build and dependency advisories. The PR remains open;
no milestone acceptance, merge or release tag follows from passing CI.
