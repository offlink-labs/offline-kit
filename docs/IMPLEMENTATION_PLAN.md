# OFFLINE-KIT — Spec-Driven Implementation Plan

**Primary specification:** [SPEC.md](SPEC.md)  

**Repository feature contract:** [REPOSITORIES.md](REPOSITORIES.md) and [REP-01–REP-08](REPOSITORY_IMPLEMENTATION_PLAN.md)

**Current state (2026-11-14):** M0 through M5 are implemented. M6 has fixture-tested browser jobs, local chat, memory controls, bundled licensed fonts, and a desktop browser fixture check in PR #22. The user confirmed seven M1 browser checks and subsequently disconnected cited chat passed. All six wireframe layouts are implemented with [production-browser evidence](ui/evidence/m6-design-completion/README.md). User visual approval was recorded on 2026-11-13. Post-redesign M1 normal-use validation has passed, including automatic Ollama installation, Settings runtime readiness and offline Chat with citations. Native accessibility/privacy, service recovery, canceled/failed jobs and missing-app fixture checks subsequently passed by user report. Missing model/catalog/SSD-root fixture scenarios and restoration have also passed on the M1. M6 implementation and acceptance validation are complete; final local code review and checks have also passed. M6 closed with PR #24. M7 development-side provisioning, rebuild, backup, portability and release-hardening evidence is recorded below; hosted CI passed in private PR #25 after a GNU Make compatibility fix; final code review and target-M1 functional checks passed. [M1 acceptance](M7_M1_ACCEPTANCE.md) records offline rebuild, second-account and physical-remount passes; the measured M1 report has now closed the remaining acceptance gate. M7 is complete for the recorded workload, with warning-level pressure and 629.13 MiB swap growth documented. The measurement/status follow-up and its final CI/merge record are tracked in PR #26.
**Execution style:** small vertical slices, one focused PR per milestone; no unattended remote software installation or large content transfers.

## Selected software additions and offline installation plan

The following choices close the previously open app/viewer decisions. Applications belong on the Mac; the encrypted SSD holds reviewed installers, language packs, model files, and game data. Stage exact version, Apple Silicon compatibility, minimum macOS, source, license, and publisher integrity evidence in the provisioning manifest before installation. Downloads remain explicit and bounded; install only after verification and the user's normal macOS installer approval.

| Purpose | Selected software | Offline assets / status |
| --- | --- | --- |
| DOCX/XLSX/PPTX editing | LibreOffice | Version 26.2.7.3 installed and launched from `/Applications/LibreOffice.app`; Writer opens. Real office-file handoff and open/save acceptance remain to verify; see [third-party app status](ui/APP_INTEGRATIONS.md). |
| Audio and video playback | VLC | 3.0.24 arm64 app handoff implemented; official DMG SHA-256, image checksum and detached VideoLAN OpenPGP signature verified; bundle copied to `/Applications/VLC.app`. Launch Services cannot resolve the app (`open -b org.videolan.vlc` fails; `lsregister` reports `-10822 from spotlight`), so visible launch, audio/video playback and offline handoff acceptance remain pending. See [third-party app status](ui/APP_INTEGRATIONS.md). |
| Local translation | Mozilla Bergamot WASM selected provisionally after bounded English↔Spanish reviews; Argos remains configured default pending acceptance | The Node 22 component spike, opt-in Python sidecar, and explicit pair-specific glossary controls are exercised on M5. The reviewed es→en glossary corrections score 10/10 on three targeted items. Finish CLI acceptance and notice review, then pass target-M1 offline/resource acceptance before changing the default. See [M5 translation evaluation](M5_TRANSLATION_EVALUATION.md) and the [Bergamot migration spec](M5_BERGAMOT_MIGRATION_SPEC.md). |
| Optional semantic retrieval | Sentence Transformers plus `intfloat/multilingual-e5-small` | Pin compatible runtime dependencies, stage model/tokenizer files with license and hashes, load in local-only mode, and measure memory and retrieval quality on the 8 GB M1 before enabling. |
| Optional game | OpenTTD | Stage the Apple Silicon macOS build plus OpenGFX, OpenSFX and OpenMSX; verify checksums/licenses, install on the Mac, and confirm first launch and gameplay with network disconnected. |

Installation sequence: (1) resolve target macOS/arm64 versions and licenses; (2) download only from official project sources into a staging area; (3) verify signature/checksum and record provenance; (4) add artifacts to the ignored SSD staging area and provisioning manifest; (5) rehearse installation from staged files with networking disabled; (6) install Mac applications with user-visible OS prompts; (7) test launch, file handoffs and offline operation; (8) record versions, hashes, results and remaining limits. Do not silently install apps or let first-run asset managers fetch content. Semantic search remains opt-in until the M1 gate passes.

**LibreOffice integration — app installed and running; real file acceptance pending:** Kiwix and VS Code real offline handoffs passed on the target Mac on 2026-11-14; exact files and Wi-Fi restoration are recorded in [handoff acceptance](ui/PREVIEW_HANDOFF_ACCEPTANCE.md). LibreOffice 26.2.7 Apple Silicon installer provenance and verification are recorded in `config/provisioning-m1.json`. With the user's approval, version 26.2.7.3 was installed at `/Applications/LibreOffice.app`; the Start Center and Writer window opened. Fixture/API coverage exists. Next verify actual DOCX/XLSX/PPTX/ODT open, edit, save, and named handoff behavior with Wi-Fi off, then record exact files and results in the acceptance evidence. Keep VLC/OpenTTD and semantic model provisioning behind this focused slice.

**Release baseline:** M6/M7 reliability, UI and hardware gates are closed for their recorded scope. See the [private v1.3.0 release](releases/v1.3.0.md) and [backup refresh](PRIVATE_RELEASE_BASELINE.md). [RELIABILITY_IMPROVEMENTS.md](RELIABILITY_IMPROVEMENTS.md) retains historical fixes and the content-quality backlog. M8 is in progress; [results](M8_RESULTS.md) record a completed audit, bounded working set and retrieval fixes, with failed/pending quality and target-M1 gates. The latest [broad-retrieval experiment](M8_BROAD_RETRIEVAL_RESULTS.md) failed its complete-support gate and is not integrated.

## Delivery progress (reviewed 2026-11-14)

Percentages describe each milestone’s defined scope, not universal source or hardware coverage. M0–M7 are complete; M6 closed in PR #24 and M7 in PRs #25/#26. Historical fixture results, user-reported hardware checks and quantitative measurements remain separately identified. Real-world answer quality and larger-library behavior are M8 work, not implied by M7 completion.

| Milestone | Completion | What it does | Status / evidence |
| --- | ---: | --- | --- |
| M0 — Baseline audit and reproducibility | 100% | Establishes a safe, repeatable starting point with audit coverage, read-only planning checks, and test/lint entry points. | Complete; M0 audit and safety test coverage merged. |
| M1 — Source registry and download manager | 100% | Provides manifest-driven content acquisition with provenance, bounded resumable transfers, integrity checks, and safe refresh behavior. | Complete; manifest v2 and downloader failure-safety coverage merged. |
| M2 — Extraction adapters and incremental catalog | 100% | Builds the offline SQLite/FTS catalog that extracts supported files, preserves provenance, and makes local content searchable. | Complete; incremental indexing, safe ZIP/PDF/text adapters, deduplication, filters, and verification merged. |
| M3 — Kiwix and curated reference packs | 100% | Adds opt-in Kiwix and curated reference material with native local-reader workflows and edition/source warnings. | Complete; offline search, repeat-skip behavior, curated-pack controls, and medical date warnings are tested. |
| M4 — Maps, travel and emergency data | 100% | Delivers offline regional maps plus provenance-aware travel, consular, and emergency reference data. | Complete; reviewed OSM regions, GeoPackages, R-Tree queries, and dated official records have acceptance evidence. |
| M5 — Translation and optional semantic search | 100% implementation baseline | Adds optional local translation, semantic retrieval, and cited Ollama answers without a hosted-service fallback. | Local adapter and semantic/RAG fixture coverage exist. Translation packages are not staged; the Argos/Bergamot comparison and target-M1 offline translation acceptance remain pending. See [M5 translation evaluation](M5_TRANSLATION_EVALUATION.md). |
| M6 — Local browser UI and mobile-ready service | 100% | Provides the six-tab localhost experience for Home, Chat, Search, Library, Download, and Settings, with previews, status, jobs, and memory controls. | Functional slices and user-reported M1 normal-flow checks are documented. The historical 85% is functional-only. D1–D6 [UI implementation and fixture checks](ui/evidence/m6-design-completion/README.md) against the [six wireframes](ui/wireframes/2026-11-12/README.md) are complete. User visual acceptance is recorded. Automatic Ollama installation, Settings runtime readiness and offline cited Chat passed on the M1 (user report, 2026-11-13), closing the runtime blocker. M1 accessibility/privacy, service recovery, canceled/failed jobs and missing-app fixture checks also passed. All three [disposable recovery scenarios](ui/M6_RECOVERY_CHECKS.md) (missing model/catalog/SSD root), including restoration, passed on the M1 by user report. Implementation, acceptance validation and [final local code review](ui/M6_FINAL_REVIEW.md) are complete. M6 closed with PR #24, merge commit `c142608bff2075ac9cd7c38c78dfa0ee272c924a`. See [M6 acceptance](ui/M6_ACCEPTANCE.md). |
| M7 — Portability, backups, and release hardening | 100% | Provides rebuild, backup, restore, portability, CI, release, and rollback evidence for durable offline operation. | Step 1 complete: confirmed M1/macOS 27.2 inventory passes 13/13 artifact checks; signed CLT 27.2 staged, Python assessment resolved, pinned npm CLI added, and compatibility bounds enforced. See [M7 provisioning](M7_PROVISIONING.md). Step 2 [disposable offline reconstruction](M7_OFFLINE_REHEARSAL.md) passed on the development M5: Python rebuilt from local wheels, UI output matched the archive, and real isolated local Chat/search passed. Step 3 [separate encrypted backup and restore](M7_BACKUP_RESTORE.md) passed: real files restored and catalog rebuilt, Git/mode/race fixtures passed, 203 regression tests passed. Step 4 [portability and recovery](M7_PORTABILITY_RECOVERY.md) passed on the M5: alternate paths/user-home fixtures, real disposable APFS eject/remount, mount-loss safeguards, and 226 regression tests. Step 5 [release hardening](M7_RELEASE_HARDENING.md) adds strict hash-locked CI, fixed file/archive issues, updated Node/npm/pypdf, private AGPL-3.0-only candidate notes and verified code/data rollback. Two npm tool advisory matches remain explicitly reviewed as unreachable for the bound build; the review expires. [Hosted CI](M7_HOSTED_CI.md) passed for corrected head `c8735f9` in private PR #25. Target-M1 CLT installation, 13/13 verification and working Git/Make passed by user report on 2026-11-14. Final review passed. Target-M1 offline Python/frontend rebuild, disconnected runtime, actual second-account and physical SSD recovery passed by user report; see [M1 acceptance](M7_M1_ACCEPTANCE.md). The [measured M1 report](M7_M1_ACCEPTANCE.md#quantitative-m1-review--2026-11-14) closes the final acceptance gate: Search 15 ms; Chat 1.075 s first observed and 105–150 ms warm; all five requests passed. Warning pressure in the final seven samples and 629.13 MiB swap growth remain explicit caveats, with no critical sample or recorded unusable workflow. M7 acceptance is complete. Implementation merged in PR #25 as `4ac1382`; the helper/evidence/status follow-up and final CI/merge record are tracked in PR #26. |
| M8 — Everyday use and content quality | In progress | Reviews selected real content, evaluates grounded answers, and observes routine M1 use without changing runtime defaults. | [Quality follow-up](M8_QUALITY_FOLLOWUP.md): original 19/19, earlier additional 8/8, six-case set 3/5 supporting contexts; independent new set 0/8. Synthesis remains unaccepted. 398 isolated tests pass; original 24 and new 12 reference targets approved. Prior hosted CI passed; latest slice needs its own CI if published. M1 acceptance and seven days remain pending. |

## Unified desktop/mobile coordination — UP-00

The [unified product package](product/README.md) adds shared acceptance requirements without changing the M0–M8 completion record. [UPI-01 through UPI-05](product/IMPLEMENTATION_PLAN.md) cover contracts/export mapping, frontend alignment, desktop managed readers/state, explicit cross-device continuation and paired release evidence. Desktop work cites [parity IDs](product/PARITY_MATRIX.md) and preserves existing CLI/API/privacy contracts. Reconcile then-merged M8 changes before touching index/search or UI memory; M8 quality and daily-use gates remain independent.

## 1. Delivery workflow for Codex

For **every** milestone:
1. Inspect the relevant code and the contract in `docs/SPEC.md`; identify gaps against existing behavior before implementing.
2. Produce a short change plan: files, dependencies, schema changes, user-facing commands, risks and test fixtures. Prefer smallest backward-compatible change.
3. Add failing tests/fixtures for the required behavior (and offline/no-network assertion where applicable).
4. Implement only the milestone scope. Run unit tests and integration tests with a temp mock SSD; do not modify the user's real drive by default.
5. Run formatting/static checks; check sensitive-data handling, traversal and atomic operations; document versions and licensing.
6. Update docs and migration notes. Show actual test commands/results; distinguish simulated tests from tests performed on the actual M1.
7. Commit to a feature branch, open a PR for review, and wait for approval before merging. **Do not automatically run downloads exceeding 100 MB, install applications or change disk settings.**

Use this template for each PR:

```
Milestone:
Requirements covered:
Files changed:
Acceptance tests + results:
Offline test evidence:
Schema / migrations:
Disk/network effects:
Security/licensing considerations:
Known limitations:
Manual user approvals needed:
```

## 2. Milestone roadmap

### M0 — Baseline audit and reproducibility (P0; do first)

**Goal:** Verify current code before adding more features.

**Tasks:**
- Review `bootstrap.sh`, `scripts/library.py`, `scripts/content.py`, `scripts/index.py`, `scripts/repos.py`, `config/`, `Makefile`.
- Run existing unit tests; add `make test` (stdlib unittest acceptable) and `make lint`/syntax checks.
- Ensure plan/list/verify/index/search never make network calls; check `make plan` does not mutate the disk.
- Test mount path validation, low disk space, interrupted download, modified remote content, invalid HTTP range response, broken ETag, corrupt ZIP, malformed manifest and dirty Git checkout.
- Add local temp-folder integration fixtures and a dry-run verification of program paths. Test `make content-plan PROFILE=starter`.
- Record unsupported behavior and technical debt in a tracked backlog. Check existing source URLs and licenses; do not silently assume they work.
- Make bootstrap shell and Python scripts deterministic enough for repeatable tests.

**Acceptance:** `python3 -m unittest discover -s tests -v` passes; `make test` exists; no unexplained network calls from read-only commands; test results appear in PR. User can safely run `make plan` on Mac.

**Dependencies:** None. **Release gate:** all subsequent milestones depend on M0.

**Status:** Complete. See `docs/M0_AUDIT.md` for the historical audit and its subsequently resolved deferrals.

### M1 — Reliable source registry and content download manager (P0)

**Goal:** One extensible manifest-driven acquisition engine.

**Tasks:**
- Schema v2 with source connector, destination path, format, license, version, refresh policy, byte caps, URL, optional trusted publisher hash; support migration from v1 `files` manifest.
- Validate uniqueness, supported connectors, source URL domains, destination confinement, symlinks and missing required properties.
- Add explicit `content-list`, `content-plan`, `content-install`, `content-update`, `content-verify`, `content-status` commands with `PROFILE`, `PACK_OVERRIDE`, `MAX_GB` overrides.
- Implement robust HTTP retry/timeouts, resumable Range (validate Content-Range and validator identity), streaming size limit, atomic writes and conditional fetch. Prevent stale `.part` from mixing versions; protect prior valid files on errors.
- Download log/state tracks each asset with errors and checksums; additive logging, no secrets. Maintain per-job transfer budget **during** streaming, not just upfront worst-case estimate.
- Handle network unavailable with clear error, existing content remains usable; allow cancellations and retries. Use state machine in spec.
- Add test server fixtures for 200/206/304/404, redirects, unknown content length and interruptions.
- Verify starter sources/rights and implement a small-source smoke test only with explicit user approval.

**Acceptance:** all HTTP fixtures pass; no overwrite on failed verification; 2nd install skips unchanged assets; update uses conditional fetch correctly; budget never exceeded; machine can be disconnected after successful download.

**Status:** Implementation merged. Automated unit and local HTTP-server acceptance tests pass; transfer reads are now bounded by remaining budget. Target-device disconnected-use evidence remains outstanding. See [M1 acceptance](M1_ACCEPTANCE.md) for the test matrix and final manual check.

### M2 — Extraction adapters and incremental catalog (P0)

**Goal:** Reliable searchable local library, not just a directory listing.

**Tasks:**
- Evolve SQLite metadata schema with stable IDs, source URL, version, license, last verified, archive vs extracted relationships, parse status and chunk offsets.
- Implement adapter registry for text/Markdown/code, HTML cleanup and PDF text. Keep each adapter local, versioned and testable; archive extraction must prevent zip-slip and decompression bombs.
- Incremental scanner skips unchanged content, refreshes changed content, deletes stale index entries, handles path moves and interrupted jobs in transactions. Track skipped encrypted/unsupported PDFs.
- Add file deduplication; exclude secrets and generated folders; report unsupported formats honestly.
- Search supports phrase/query, source/type/date filters, snippets, file provenance and basic relevance. Optional simple CLI JSON output.
- Add `make index`, `make index-verify`, `make index-stats`, `make search Q=...`.

**Acceptance:** fixture with adds/edits/deletes/renames is accurate on second scan; no stale results; no shell/network side effects; PDF sample searchable with page citation; incomplete/archive edge cases fail safely; file metadata is inspectable.

**Status:** Complete. Acceptance evidence is recorded in [`docs/M2_ACCEPTANCE.md`](M2_ACCEPTANCE.md): temporary-fixture checks pass for incremental add/edit/rename/delete behavior, unchanged rescans, rollback, archive and PDF handling, search citations, provenance, metadata, verification, and local-only execution. The focused index suite passes 20/20. The full suite ran 482 tests; six unrelated loopback HTTP fixture tests could not bind sockets in the sandbox.

### M3 — Kiwix and curated reference packs (P1)

**Goal:** Useful reference material at scale, without wasteful duplication.

**Tasks:**
- Add opt-in Kiwix connector resolving concrete ZIM editions (mini/nopic), file size/licensing information, pinned source URLs and local Kiwix-reader integration. Avoid loading full English Wikipedia by default.
- Implement curated packs for programming/data science, medical, survival, encyclopedia/dictionary, travel and public-domain books; track provenance and freshness.
- Support manual-source imports and license review. Publisher-provided hashes where available.
- Link Kiwix native search to unified UI instead of extracting every article.
- Document offline reader installation, file association, resource usage and verified use without Wi-Fi.

**Acceptance:** user can select and download one small current ZIM, view/search without internet, see edition/date and its storage footprint; repeats do not redownload unchanged archives. Medical references show clear source/edition warnings.

**Status:** Complete. The manifest supports a concrete disabled-by-default Kiwix ZIM source, the downloader refuses it unless explicitly enabled, and `make kiwix-status` / `make kiwix-open` integrate an installed native reader without network activity. Simple English Wiktionary `2026-10` was opened and searched locally while disconnected. The curated candidate CSV preserves the required medical, public-safety, travel, programming, public-domain, and map constraints. M3 evidence is recorded in [M3_ACCEPTANCE.md](M3_ACCEPTANCE.md). M4 retains responsibility for map-reader selection and map data.

### M4 — Maps, travel and global emergency data (P1)

**Goal:** Searchable offline geographic and country information.

**Tasks:**
- Distinguish raw OSM PBF data from map-ready formats. Select a Mac-compatible offline renderer/reader before claiming navigation features.
- Opt-in regional packs (Georgia, Valencia, Portugal first) with licenses, size caps and version dates.
- Structured travel/embassy schema: `country_code`, `city`, `name`, `type`, `address`, `phone_e164`, `source_url`, `verified_at`, `valid_until`, `notes`.
- Build importer from authoritative sources where licensing and stable APIs permit; otherwise manual validated datasets. No unapproved scraping.
- Geographic search using SQLite R-Tree / appropriate spatial extension; location should be explicitly user-supplied when Mac GPS unavailable.
- Emergency UI flags stale or uncertain numbers, lists source and tells user to confirm before travel.

**Acceptance:** query stored consulate records and map places offline; display exact provenance/age; fail closed on unverified records; region data available without internet; no false claim of real-time emergency accuracy.

### M5 — Translation and optional semantic search (P1/P2)

**Goal:** Natural-language search and offline translated content where hardware allows.

**Tasks:**
- The controlled English↔Spanish bake-off, Spanish→English review and glossary re-score, and Node 22 component spike are recorded in [M5 translation evaluation](M5_TRANSLATION_EVALUATION.md). The Python-managed sidecar is opt-in and Argos remains the active default. Complete CLI acceptance and notice review, and pass target-M1 offline/resource gates before switching defaults.
- Maintain an explicit language-pair registry with verified runtime/model versions, source URLs, package-specific licenses, sizes and SHA-256 values. Start with English↔Spanish, then add English↔Italian and English↔Portuguese where reviewed packages/models support the directions. Keep acquisition opt-in and install from staged SSD assets.
- Opt-in lightweight embeddings with model assets pinned to SSD; selective chunking and vector index. Keep SQLite FTS baseline.
- Local RAG with Ollama on M1 8 GB; source-grounded answers, file/page citations, local-only network binding and configurable max memory/context. Never silently fall back to a hosted API.
- Graphify only where code/document relationships add value; benchmarks before broad index generation.
- Retrieval evaluation set of at least 20 queries, including negative questions and stale/contradictory sources.

**Translation acceptance:** verified staging/install and status for each enabled pair; translation works with networking disabled on the target M1; missing pairs fail clearly without downloading; quality, cold/warm latency, memory, and installed footprint are recorded. Record the runtime decision after the paired evaluation; preserve FTS and other M5 acceptance gates independently.

**M5 acceptance:** works in airplane mode; answers cite local content; gracefully refuses when a source isn't available; memory limits respected; baseline search unaffected if embeddings disabled. Translation runtime selection alone does not close M5.

### M6 — Local browser UI and mobile-ready service (P1)

**Goal:** Make content accessible without Terminal. Deliver the six-tab design as well as its functional behavior.

**Required workstream — UI design completion:** D1–D6 are implemented and fixture-tested as of 2026-11-13. User visual approval and native target-M1 rechecks are complete, as tracked in the [UI plan](ui/IMPLEMENTATION_PLAN.md#required-m6-workstream--ui-design-completion) using the [Home, Chat, Search, Library, Download, and Settings wireframes](ui/wireframes/2026-11-12/README.md) as acceptance targets. This is M6 scope, not deferred M7 work. Functional completion, visual completion, and target-hardware acceptance must be reported separately.

**Tasks:**
- Keep frontend source in a tracked React + TypeScript application under `frontend/`, built with Vite and a committed lockfile. FastAPI source is tracked, serves the verified compiled assets and local API from one loopback origin, and does not require Node/npm at runtime. Follow [UI technical architecture](ui/TECHNICAL_ARCHITECTURE.md).
- Bundle runtime assets locally, including Poppins, Lexend, and JetBrains Mono with license notices. Pin the Node/package-manager toolchain and stage the cache/artifacts required for offline rebuilds; no runtime CDN, telemetry, remote image, or hosted-AI fallback.
- Implement unified catalog search, category filters, download status, storage/readiness, provenance, explicit reindex actions, and activity-oriented navigation.
- Complete the persistent six-destination sidebar, Home shortcuts/shelves, separate Search view, Library cover grid/details, and Chat/Download/Settings layouts against the wireframes. Bind all content and status to real data, with truthful empty/unavailable states. Preserve existing functional controls and privacy guarantees.
- Capture each redesigned tab in the production bundle using synthetic fixtures; compare to its target, document deviations, obtain user design acceptance, and repeat responsive, accessibility, offline, and functional regression checks.
- Add safe file previews and named, allowlisted app handoffs using canonical catalog IDs; validate approved-root containment and never accept arbitrary client paths or commands.
- Desktop/laptop browser first; narrow-window layouts remain usable. iPhone support is future work, not a first-release promise. Do not enable LAN or authentication-less remote access by default.
- Add activity logs, progress and cancellation, user-controlled content pack selection. Implement the approved local privacy, memory, deletion, cleanup, and backup-boundary contract in [UI_PRIVACY_AND_RETENTION.md](UI_PRIVACY_AND_RETENTION.md).
- Keep same-origin loopback requests with restrictive CSP, Host/Origin validation, and CSRF protection for state-changing operations. Implement accessibility checks and offline no-CDN assets.

**Acceptance:** the production bundle is served by FastAPI and loads without network or external runtime requests; desktop browser searches and opens only approved local items/apps; status reflects actual mounted SSD and model availability; unsafe paths and arbitrary commands are rejected. The privacy/retention acceptance tests in `UI_PRIVACY_AND_RETENTION.md` pass in a temporary SSD fixture, including no-store responses and source-file preservation. All six tabs and the shared shell pass the [design completion gate](ui/IMPLEMENTATION_PLAN.md#design-completion-gate-phase-5), with per-tab screenshot comparisons and user design acceptance recorded in [M6 acceptance](ui/M6_ACCEPTANCE.md#ui-design-acceptance). Existing functional passes and the wireframe images alone do not satisfy this gate.

**Hardware sequencing:** The target 8 GB M1 can run the [M6 browser/accessibility subset](TARGET_M1_ACCEPTANCE.md) after PR review. Complete the full disconnected model, memory-pressure, provisioning, and recovery run after M7. M6 fixture/browser evidence does not substitute for either target-hardware result.

### M7 — Portability, backups, release hardening (P1)

**Target-M1 follow-up (2026-11-14):** The user reports staged Command Line Tools
installed successfully, 13/13 artifact verification passed on the M1, and Git
and Make work. [The target record](TARGET_M1_ACCEPTANCE.md#m7-target-m1-provisioning-report--2026-11-14)
retains that user-reported scope. [First-run setup guidance](COMMAND_LINE_TOOLS.md)
now checks actual developer-tool readiness and gives verified offline or explicit
online installation steps. Hosted CI passed on `75f0943`: macOS 287 tests passed;
Linux 284 passed with three expected macOS-only skips; frontend, advisory/license
and rollback checks passed. [Follow-up evidence](evidence/m7-developer-tools/README.md)
records the exact runs. Subsequent [M1 functional acceptance](M7_M1_ACCEPTANCE.md)
passed: offline Python/frontend rebuild, cited Chat/refusal/privacy, green memory
pressure, actual second-account operation and physical SSD recovery. The user
confirmed all tests passed but retained no numeric metadata. Final review passed;
the subsequent [automated M1 report](M7_M1_ACCEPTANCE.md#quantitative-m1-review--2026-11-14) now supplies response times, memory and swap. All five requests passed; normal-to-warning pressure and swap growth are retained. This closes M7 acceptance for the recorded workload. The [capture helper](M7_MEASUREMENTS.md) remains available for future comparisons.

**Completed slice (2026-11-13):** [Step 1 — M1 provisioning inventory](M7_PROVISIONING.md). Target confirmed as MacBook Air (M1, 2020), 8 GB, Golden Gate 27.2. All 13 baseline artifacts verify; Git/Python installer blockers are resolved for this target. The [disposable offline build rehearsal](M7_OFFLINE_REHEARSAL.md) also passed on the development M5, including a corrected empty-cache Python procedure and real local runtime smoke. The [backup/restore slice](M7_BACKUP_RESTORE.md) also passed with a real private snapshot on separate FileVault-encrypted internal storage, verified SSD restore and rebuilt catalog. The [portability/recovery slice](M7_PORTABILITY_RECOVERY.md) also passed, including a real disposable APFS image eject/remount, moved checkout, synthetic backup/restore and simulated user-home checks. The [release-hardening slice](M7_RELEASE_HARDENING.md) adds local CI/security/license and pinned rollback evidence plus private release-candidate notes. [Hosted CI](M7_HOSTED_CI.md) passed after fixing GNU Make path resolution on Linux. Final code review and user-reported M1 functional acceptance have passed. The subsequent measured M1 report closes the quantitative gate with its documented memory caveat; M7 acceptance is complete. Measurement tooling and final evidence are tracked in PR #26.

**Goal:** Reproducible, safe operation on Mac and a migration path to Pi.

**Tasks:**
- Offline installer cache manifest with publisher verification and compatibility; document which artifacts are not portable between Mac architectures or Linux.
- Define the SSD-owned runtime contract: `bin/` launch shims, SSD-local Python/interpreter and package caches, local model store, runtime/log paths and rebuildable environments/indexes. Keep the Mac-side tool layer explicit and minimal; Docker is optional for development/CI, not a baseline runtime dependency.
- Add a provisioning manifest that maps every required host tool, Python lockfile/cache set and model to a staged artifact, version, license, source, architecture, macOS compatibility and verification evidence. Distinguish a local transfer hash from publisher authenticity.
- Add an offline recovery test on a clean simulated compatible Mac profile: install only staged host artifacts, recreate a locked Python environment with `uv sync --offline --frozen`, start loopback-only Ollama from the SSD model store, and validate local search/inference with networking disabled.
- Provide a non-secret runtime configuration example. Ignore actual `.env` files; do not make a `.env` file a prerequisite for baseline local use.
- Rebuild procedure for encrypted SSD, mount-path changes, different Mac user account and a replacement Mac.
- Separate backup for personal projects/metadata; restore/index rebuild command; snapshot verify.
- Safe shutdown: stop local services before eject; detect unmounted drive, never write to unintended host path.
- CI unit/integration tests (without real user data), security/license checks, versioned release notes and rollback procedure.
- Raspberry Pi server mode documented as future architecture, not prematurely implemented.

**Acceptance:** recover from a clean simulated SSD using manifests + test fixtures; restore from backup; smoke-test offline; all core commands documented and tested.

**Final hardware gate — complete:** [TARGET_M1_ACCEPTANCE.md](TARGET_M1_ACCEPTANCE.md) and [M7_M1_ACCEPTANCE.md](M7_M1_ACCEPTANCE.md) record target-M1 acceptance, including the memory/swap caveat. The result covers the recorded workload only.

### M8 — Everyday use and content quality (in progress)

See [M8_PLAN.md](M8_PLAN.md) for scope, sequence and acceptance gates, and
[M8_ACCEPTANCE.md](M8_ACCEPTANCE.md) for actual failed/pending gates.
M8 starts from private v1.3.0. Execution is authorized; keep runtime settings
unchanged. Continue from [recorded results](M8_RESULTS.md), not a fresh M7 rebuild.

### Repository Library — REP-01–REP-08 (implementation in progress; acceptance open)

The accepted repository-acquisition direction is documented in the
[repository contract](REPOSITORIES.md) and the dedicated
[REP-01–REP-08 plan](REPOSITORY_IMPLEMENTATION_PLAN.md). REP-08 defines the
acceptance gate for the first manual-clone alpha by composing the required
parts of REP-02, REP-04 and REP-05; it does not mark those milestones complete.
The track extends
Library → Repos and reuses the existing SSD roots, Git registry, local catalog,
index and jobs. The manual remote clone, Repos UI, repository indexing status,
and path-scoped chat slice is implemented in the current checkout; local
discovery/copy and configured Git CLI behavior remain the existing baseline.
REP-08 acceptance evidence is still open, so do not mark a repository milestone
complete yet. Starter-pack candidate names and suggested licenses come from the supplied proposal;
upstream ownership, license terms, immutable commits, clean clones, measured
footprints, full asset/data rights, and offline behavior have not been verified
here. None is approved for installable UI state yet.

## 3. Dependency sequence

```text
M0 audit/tests
   |
M1 downloader + manifest
   |
M2 extraction + indexing
   +---- M3 Kiwix content
   +---- M4 Maps + consular
   +---- M5 Translation/semantic
             |
          M6 dashboard
             |
        M7 release hardening
```

M3/M4/M5 can progress in parallel after M2 API/schema contracts stabilize. M6 can begin with a small read-only UI after M2 and expand as adapters arrive.

## 4. Prioritization rules

- **P0:** Safety, reliable downloads, predictable offline behavior, index correctness, source provenance.
- **P1:** Kiwix, geographic and medical/travel references, search dashboard, ease of maintenance, portability.
- **P2:** Embeddings/Graphify, media browser, optional games, richer graph traversal, multi-device integration.
- Don't pursue costly semantic indexing while keyword catalog and source provenance are unreliable.

## 5. Historical initial delivery tranche

The M0-only delivery instruction applied to the first Codex session and has been completed. Use the status notes above and the evidence checklist below for subsequent work; do not infer that an implemented feature has passed unrecorded live-source or actual-hardware acceptance checks.

## 6. Evidence and change-control checklist

- [ ] Requirements/story IDs cited in PR
- [ ] Unit/integration tests and exact commands captured
- [ ] Offline/no-network assertions for read-only functionality
- [ ] Disk and network side effects clearly disclosed
- [ ] No hardcoded secrets or personal paths beyond SSD root
- [ ] Data/license/provenance and source update dates addressed
- [ ] CLI backwards compatibility or migration documented
- [ ] Memory/storage budgets addressed for 8 GB Mac and 500 GB SSD
- [ ] No automatic merge, push, large download or disk formatting
- [ ] Manual smoke tests requested only when necessary

## Accepted Maps delivery track — 2026-11-15

The [accepted mapping decision](maps/README.md) adds MAP-01–MAP-07 alongside M0–M8, MOB and UPI. No MAP milestone is complete. M4 remains complete for its original GeoPackage/CLI/travel scope; that completion does not establish the interactive Maps product.

Follow the [MAP roadmap](maps/MILESTONES.md): MAP-01 renderer proof → MAP-02 package lifecycle → MAP-03 SSD import/catalog integration. MAP-04 phone feasibility/implementation and MAP-05 search are P1; MAP-06 GPS/routing and MAP-07 terrain/knowledge are P2. Mobile work coordinates with MOB-01/02/09 and shared contracts with UPI; neither track inherits acceptance from the other. Initial desktop entry is Library/Browse → Maps and the Home map action. Release/navigation changes require implementation evidence. Retire M4 only after a recorded migration decision.

## RWD P1 — responsive frontend (2026-11-18)

Authorized slice: RWD-01 responsive navigation, RWD-02 visible connection status,
and RWD-03 compact Chat. Implementation and evidence are tracked in
[the responsive review](ui/RESPONSIVE_REVIEW.md). RWD-04/05 are now implemented as the authorized P2
slice with separate synthetic browser validation. This slice does not alter historical M6/M7 acceptance or close
MOB/physical-device gates.

## V1 embedded reading — 2026-11-24

User-authorized EPUB/MOBI reading via pinned foliate-js is implemented locally.
PDFs retain Preview handoff and ebooks retain Calibre fallback. Reader UI,
SSD-local resume/bookmarks, isolated rendering and focused tests are complete.
See [scope, test results and remaining platform validation](ui/READER.md).

## Integrated desktop review — 2026-11-25

The [combined review record](ui/INTEGRATED_REVIEW_2026-11-25.md) covers Music,
unified Search, Library presentation, and content-catalog phases 1–4.
It preserves the historical acceptance boundaries above.
