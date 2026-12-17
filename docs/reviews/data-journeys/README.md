# Disposable data journey traces — #37 / #18

Six API-level fixture journeys passed on 2026-12-16. A follow-up recovery slice added a rollback edit check and a tested backup include/exclude matrix. The final comparison found no unclassified observed paths or missing journey mappings. The inventory now contains 76 stores and 19 operations.

This is a bounded rehearsal. The full local suite passed 1,624 tests. It does not close physical/runtime acceptance under #37 or independent reader acceptance for #40. Rollback behavior was changed in the related #18 slice. The 78 pending #40 files match their pre-trace SHA-256 hashes.

## Read the evidence

- [Reviewer record](review.json): procedure, revision, result, reviewer and evidence for each journey.
- [Machine-readable trace](trace.json): attempted file mutations, persistent before/after hashes, network events, assertions and implementation hashes.
- [Classified findings](findings.json): corrected inventory omissions and open recovery/observation gaps.
- [Recovery contract](RECOVERY_CONTRACT.md): what the current backup and rollback commands keep.
- [Inventory reference](../../reference/DATA_OWNERSHIP.md): ownership, sensitivity, lifecycle and fixture matching rules, generated from [one inventory](../../../config/data-ownership.json).
- [Test results](checks.json): commands, counts and scope.

The trace records relative fixture paths and hashes. It contains no prompts, answers, credentials, real user files or absolute temporary paths. Preparation and cleanup are outside the measured journeys.

| Journey | Recorded mutation attempts¹ | Persistent file changes | Observed network | Checked outcome |
| --- | ---: | ---: | --- | --- |
| Setup | 24 | 4 | None | Ready workspace; open/resume retain kit identity |
| Indexing | 1 | 1 | None | Repeated text indexing leaves one catalog record and preserves source bytes |
| Chat | 1 | 1 | One loopback lookup and connection | Saved exchange survives re-open; auto-save off and Delete memory work |
| Export | 9 | 3 | None | Diagnostic projection excludes private canaries; simulated saved bytes match preview |
| Restore | 14 | 5 | None | Configuration/project bytes round-trip; UI state and knowledge remain excluded |
| Update and rollback | 93 | 17 | None | Update retains UI database; later edits block rollback by default; explicit retention leaves them in the adjacent copy |

¹ Distinct event/path pairs after temporary identifiers are normalized. An attempted mutation can fail or leave bytes unchanged. These are not write syscall counts. Persistent changes are measured by file hashes; they do not include directory metadata.

## What changed in the inventory

Setup lock/publication files and backup/restore staging now have explicit store classifications. Local workspace creation now has its own operation; an online setup/download operation did not describe it. Journey lists now include the observed underlying stores, including diagnostic files copied by the whole-folder upgrade. Matching rules are exact fixture shapes, not recursive permission grants. A new file under a known directory still fails classification.

The empty `.setup.lock` remains after successful setup. Publication files are transient. Recovery staging contains copies of selected private data until publication. Normal cleanup is implemented; abrupt-termination cleanup remains unqualified. Do not infer secure erasure from file deletion.

## Recovery gaps remain open

1. **P0 — broader recovery policy (#18).** The current metadata contract and its fixture matrix are explicit: configuration, projects, library state and product identities are included; UI state, knowledge, search catalog and models are excluded. Product acceptance must decide whether this scope meets the intended recovery promise. Current fixture tests cover corruption and interrupted publication.
2. **P0 — rollback handoff (#18).** Rollback now blocks when data differs from the adjacent pre-update copy. `--retain-upgraded-copy` is an explicit choice that keeps later edits in the adjacent upgraded folder. The active older copy does not receive those edits. A user-facing inspect/merge flow and physical APFS qualification remain open.
3. **P1 — qualify interrupted sensitive staging (#37).** Interrupt setup, backup and restore at each publication boundary. Enumerate remnants, verify restrictive permissions and prove cleanup never removes unrelated files. The current successful-path traces do not establish crash recovery.
4. **P1 — observe the complete application (#37).** The production-bundle support-report and recovery browser checks pass with blocked external requests. Add other browser journeys, real model subprocess coverage and OS-level filesystem/network observation. Include saved/session-only chat, restart, deletion, refused answers and prepared/interrupted setup. Cover native SQLite sidecars and real APFS exchange separately.

## Reproduce the fixture comparison

Use the repository's provisioned Python test environment. Dependencies are declared in `requirements-ci.txt`; the harness does not install packages or download models.

```sh
python3 scripts/check_data_inventory.py
python3 -m unittest discover -s tests -p 'test_data*.py' -v
python3 scripts/trace_data_journeys.py --output /tmp/data-journeys.json
```

The harness creates its own temporary tree. It accepts no existing workspace path. It needs permission to bind a server on `127.0.0.1` at an available port. Unexpected Python network attempts and child process starts fail before dispatch. Fixture assertions must run without Python optimization.

CI runs the comparison after installing its locked dependencies. A missing store mapping, new observed path or missing operation mapping produces a nonzero result. CI integration is configured; no remote CI result is claimed here.

## Read the limits before using these results

`fs_usage` requires root and `tcpdump` cannot open a BPF capture device on this host. No privileged OS trace was taken. The existing Ollama service was not listening on port 11435, so a real-model process trace remains open. The six-journey reviewer record is a neutral agent self-review; a fresh reviewer still needs to sign off before issue closure. The related #17 release gate can consume the full-suite, source-scan and packaged-browser evidence here, but this local candidate is not a published release artifact.


Setup uses injected volume metadata and does not run installers. Chat exercises production request construction, then redirects the validated `127.0.0.1:11435` destination to a disposable HTTP server. It does not contact an installed model service. The API trace simulates export saving. A separate production-bundle browser check exercises preview, download, local/session storage and external-request blocking; see the check results. Other browser journeys remain open. The production-bundle recovery browser fixture passes missing model, missing catalog and missing fixture root, with no external request.

Update uses the production verification/copy/rollback code with a small synthetic release manifest. The default rollback block and explicit retained-copy choice are exercised. Volume and stopped-process inspection are mocked. Copy and three fixture renames emulate native APFS clone/exchange; the temporary `swap` directory is harness-only. This cannot establish atomicity or power-loss safety. Recovery uses production metadata copying, manifest verification and publication with mount enforcement disabled on disposable directories.

CPython audit hooks record attempted Python mutations. Before/after snapshots capture persistent native SQLite changes, but cannot see native sidecars created and removed between snapshots. Existing ancestor directory creation attempts return EEXIST; ancestor content is unchanged. This harness is neither an OS sandbox nor a packet capture. No observed external connection in these fixtures is narrower than a product-wide no-network guarantee.
