# Rehearse and review a release rollback

Rehearse code and data compatibility before activating older source. The bundled
fixture uses the reviewed M6 source in `tests/fixtures/rollback-baseline.json`.
A pass covers that source and the synthetic workload only. Review security and
dependency compatibility before selecting a real replacement.

For a routine Alpha.4 upgrade reversal, use the [Alpha.5 upgrade guide](releases/v0.1.0-alpha.5.md).
For project/configuration recovery, use [backup and restore](RECOVERY.md).
Record release decisions through [release acceptance](RELEASE_ACCEPTANCE.md).

## What is rolled back

Keep code, rebuildable artifacts and original/private data distinct:

| Layer | Rollback treatment |
| --- | --- |
| Reviewed application code (`scripts/`, `src/`, bootstrap/Makefile) | Select the exact reviewed source snapshot; preserve the previous code for roll-forward |
| Locked dependencies, interpreter, compiled frontend | Use the selected revision's compatible staged inventory; rebuild in a new environment before activation |
| Catalog and optional search derivatives | Retain the candidate copy for diagnosis, then rebuild from original content with the selected code |
| Projects, downloaded content/models, configuration, download metadata | Preserve in place; code rollback must not replace or delete them |
| Private UI conversations/settings | Preserve separately; verify schema compatibility before an older version opens the live state |
| Host applications and OS | Not automatically downgraded; require separate compatibility review and validation |

`make backup-create` protects its documented project/configuration selection;
it deliberately excludes private UI history, downloaded library/model assets and
runtime environments. It is not a whole-release or whole-disk backup. Keep any
additional state copy on encrypted storage and out of Git/release artifacts.

## Rehearse before activation

From the trusted checkout, use a Python environment containing the CI-locked web
and PDF test dependencies. The bundled source fixture works without the original
Git history; the command performs no fetch or installation. Choose a new report path:

```sh
python3 scripts/validate_release_rollback.py \
  --baseline fixture \
  --report /path/to/new-rollback-result.json
```

Use `--python /path/to/isolated/python` if the worker environment differs from the
interpreter running the command. `--temporary-parent` can select an existing
scratch parent; the command always creates its own new disposable directory and
never accepts a live workspace as the test target. Existing reports are refused.

The harness:

1. Verifies the bundled baseline archive and its per-file manifest before
   extracting a bounded set of regular source files. An explicitly supplied
   hexadecimal local commit ID still uses `git archive`. It snapshots tracked candidate
   code, including reviewed working-tree edits. It excludes configuration,
   projects, runtime state and untracked files. Source manifests retain exact
   per-file hashes; changed/symlinked snapshots cannot execute.
2. Creates original synthetic project/reference files, configuration and download
   metadata, with their hashes recorded before testing. No personal project code
   is executed.
3. Runs baseline and candidate code in separate Python processes against the
   same synthetic data. Each version builds/verifies/searches the catalog and
   uses the real FastAPI in-process API to append a synthetic cited conversation.
4. Preserves the candidate catalog separately, selects baseline code again,
   rebuilds its catalog and confirms prior conversation/settings remain readable
   and writable. The conversation grows from two to four to six messages;
   Chat/history retain `no-store` responses throughout.
5. Verifies original source/configuration/download-metadata hashes after every
   phase, rejects an intentionally corrupted source snapshot before execution,
   and removes its own scratch directory on completion.

Python socket connection calls are denied in worker processes. The local M7 run
also used macOS `deny network*`; the API transport is in-process, with a synthetic
answer provider, and starts no listener or model service. See the aggregate
[rollback evidence](evidence/m7-release-hardening/rollback.json).

The harness binds each trusted version's index ROOT/DB and API root explicitly
to the disposable workspace. It validates code/data compatibility and catalog
reconstruction. It does not install an old application over the active checkout,
switch a running service, downgrade dependencies or prove physical recovery.

## Controlled production procedure

1. Record the current and intended source revisions and the rollback reason.
   Review whether the older code reintroduces a known vulnerability. Stop UI,
   downloads, indexing and the managed model service normally; verify that no
   writer remains before taking consistent state copies.
2. Verify the separate encrypted project/configuration backup. Preserve current
   configuration, download metadata and any desired private UI state independently;
   UI state is intentionally outside the project backup. Record hashes locally.
3. Stage the selected trusted code in a new directory, inspect the manifest and
   notices, and prepare its compatible runtime/frontend from the retained locked
   artifacts. Never run an unreviewed downloaded repository or installer.
4. Run this rehearsal and the selected revision's offline smoke against copies.
   If private-state schema compatibility is unknown or fails, stop the rollback:
   retain the candidate state and use a fresh session-only state for any separately
   approved recovery. Do not delete/migrate history merely to make startup pass.
5. With services stopped, preserve the active code/environment/static bundle in
   separately named rollback/roll-forward directories. Activate only the reviewed
   replacement code and rebuilt artifacts; preserve original project/content,
   model, configuration, download-metadata and compatible UI-state paths. Ensure
   the whole selected code set is present before restarting; an interrupted copy
   is not an active release. Do not reset/clean the working checkout or use a
   broad archive extraction over personal data.
6. Retain the candidate catalog for diagnosis, rebuild the selected code's catalog,
   and check source hashes, search, citations/refusal, UI history/settings and
   localhost/no-store behavior while disconnected. Use a compatible restored
   UI-state copy only after its compatibility checks pass. If smoke fails, stop
   services and restore the retained candidate code/artifacts without replacing
   original/private data.
7. Record the activated revision, artifact hashes, checks and reason. Retain the
   prior code/state until the recovery is accepted; do not publish private data
   or change repository visibility.

Activation on a real drive requires a separate, explicit decision. The linked M7
evidence records a disposable compatibility rehearsal; it does not establish
production activation or physical recovery.

Check the harness boundaries locally with
`python3 -m unittest discover -s tests -p test_release_rollback.py -v`.
