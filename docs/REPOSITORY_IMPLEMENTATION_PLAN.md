# Repository Library Milestones

**Status:** The REP-02/04/05 alpha slice is implemented in this checkout; REP-08 acceptance remains open. See the progress record below. No milestone is marked accepted.

These milestones add acquisition to the existing **Library → Repos** screen. They use current managed SSD roots (`knowledge/repos/`, `repositories/`, `projects/`), the configured Git registry, and the existing catalog/index/job foundations. They do not create another storage root or replace current CLI commands. Each milestone is a reviewable slice; start the next only after review of the prior slice.

## REP-01 — Contract and migration design

**Deliverable:** Record current repository roots, Git manager behavior, browser/import APIs, search/index limits, and job/catalog integration points. Specify the stable repository ID, private local provenance, state transitions, and a migration that preserves all existing projects and reference repositories.

**Exit criteria:** No new storage root or duplicate catalog/index; CLI compatibility is documented; migration is reversible and fixture-tested; `knowledge/repos`, `repositories`, and `projects` remain discoverable; no existing files are moved or deleted implicitly.

## REP-02 — Acquisition jobs and remote clone

**Deliverable:** Add a server-validated, cancellable acquisition job for public HTTPS Git URLs and curated pinned commits. The alpha URL allowlist is GitHub, GitLab, Codeberg, and Bitbucket. Keep Git subprocess arguments structured, allow only HTTPS, reject redirects and private-address DNS results, disable interactive prompts and inherited Git configuration/credential helpers, use an inert hooks path, and do not run hooks/scripts, submodules, package installs, or LFS downloads. Stage on the destination volume, verify the origin and any pinned `HEAD`, then publish and register in the existing SQLite catalog.

**Exit criteria:** URL normalization rejects issue/tree/blob and unsafe forms; clone progress/errors are actionable and redact credentials; clone cancellation, timeout, no Git, network loss, SSD loss, insufficient space, duplicate source and pin mismatch leave no ready partial record; existing `make repos-*` behavior remains compatible. Default remote clones are shallow with an explicit limited-history explanation. Full history is not required for the first slice.

## REP-03 — Local Git clone, folder snapshot, and file import

**Deliverable:** Expose three distinct operations: independent local Git clone of committed content; safe working-files snapshot of a Git or non-Git folder; ordinary single/multiple file import through the current library import flow. Preserve source data and supported file modes.

**Exit criteria:** A fixture containing committed, modified and untracked files proves the clone/snapshot distinction. Local clones do not use hardlinks, shared object stores or external alternates. Worktrees and unsupported Git storage get clear guidance. Snapshot defaults omit `.git`, dependency environments/caches, build outputs, and recognizable secret files; exclusions are previewed/reported, and secret exclusions cannot be overridden. Git ignore rules do not suppress ordinary working files by default. Symlinks and special files are not dereferenced and are skipped/reported. Traversal, overlap, path escape, case collision, duplicate destination, source mutation, file/size limits, free-space and SSD-remount cases fail safely. Cancellation and errors remove only the operation's staged files.

## REP-04 — Library → Repos acquisition UI

**Deliverable:** Extend the current Repos screen with **On your SSD** and **Starter pack** views, plus **Add repository** choices for Clone Git URL, Import local repository/folder, and Import files; retain **Find on this computer** as discovery. Add installed-versus-curated states, empty/offline/error states, job progress, cancellation, retry, duplicate choices and readable import semantics. In the initial alpha, only URL clone is enabled; local import remains unavailable until REP-03 passes, and the Starter pack view must show no installable candidates until REP-06 verification passes.

**Exit criteria:** The UI accurately distinguishes committed clone content from current working-file snapshots, previews destination/size/exclusions, does not display unverified repositories as installable, and exposes only actions supported by the backend. Keyboard, screen-reader, narrow viewport, focus restoration, and high-contrast behavior meet existing Library patterns. Existing Library categories and six-destination navigation remain intact.

## REP-05 — Browse, index, search, and scoped local chat

**Deliverable:** Connect managed repository IDs to existing file browsing, README preview, global search/index, and local chat retrieval. Add repository-scoped AI context and citations; maintain separate acquisition and indexing status. Explicit VS Code and Zed folder handoffs remain planned follow-on work. The optional OpenCode agent handoff has its own [post-alpha plan](OPENCODE_INTEGRATION_PLAN.md) and is documentation-only until separately authorized.

**Exit criteria:** Acquired repositories are browseable before indexing completes and when indexing fails. Repository scope excludes results from other repositories unless the user deliberately broadens scope. Citations identify relative path and line range where supported; opening a citation respects path containment. Changed/deleted files update the index without stale chunks. Sensitive files, `.git`, binaries, generated folders, caches, oversized files, and external symlinks are excluded according to index policy. Offline search/chat uses local models and indexes only. README and source content remain untrusted data. **Open in VS Code** and **Open in Zed** are explicit, shown only when the allowlisted app is available, and open the managed repository folder without executing code or installing the editor. Test detected/missing-app states and each handoff.

## REP-06 — Curated Developer Starter Pack

**Deliverable:** Add an opt-in curated pack backed by the existing Git source registry and the same acquisition job service as manual URL clones. Show item-level state and retry failed items without recloning successes.

**Exit criteria:** Each enabled item has verified original owner/URL, immutable commit, successful clean clone with matching `HEAD`, reviewed license and bundled asset/data rights with attribution evidence, measured clone footprint including `.git`, browse/index verification, and offline restart/remount evidence. Unverified entries remain unavailable, not installable. No placeholder upstream is invented for `tiny-search` or `sensor-lab`. Chinook requires explicit data and asset rights review in addition to its repository license. No unverified aggregate size is advertised. Install is opt-in and does not add network access to app startup.

## REP-07 — Update, removal, portability, and recovery

**Deliverable:** Add explicit update/reindex/reveal/remove flows, safe handling for dirty/diverged/detached repositories, restart reconciliation, and portable root-relative registry state.

**Exit criteria:** Remote updates are fast-forward-only on a clean tracking checkout. Curated changes remain pinned and explicit. Local-source updates explain source availability; snapshots offer re-import as a new copy. Removal confirms managed files, dirty/user-created content and measured size, cancels jobs, and removes only the managed destination plus local index/catalog state. Missing mount is not treated as deletion. Interrupted staging and inconsistent registrations reconcile on restart without deleting unrecognized data. Offline restart and SSD mount-path change preserve access.

## REP-08 — Repos alpha vertical slice and acceptance

**Purpose:** Define the first usable Repos alpha as one coherent, reviewable user journey. This is a release/acceptance milestone over REP-02, REP-04 and REP-05, not a replacement for their implementation tasks. Alpha does not imply the starter pack or broad local-import support is ready.

**Deliverable:** From Library → Repos, the user can explicitly submit one public HTTPS Git URL, see a bounded acquisition job with progress and actionable failure/cancel states, and acquire a managed repository on an existing SSD root. The app verifies and registers the staged clone before showing it as ready; the user can browse its files and README, index it, search it, and ask local chat a question scoped to that repository with file citations. Acquisition and indexing status are distinct. The workflow preserves offline startup and does not execute project code, install dependencies, fetch submodules/LFS, or run hooks.

**Alpha scope and exclusions:** Use shallow clones by default and disclose limited history. A successful clone remains browseable if indexing fails. Do not expose Starter pack entries as installable in this slice. Do not claim ordinary folder/file imports are supported until REP-03 safety and semantics pass. Existing local discovery/copy may remain available with its current explicit disclosure; it is not counted as satisfying alpha import semantics. Updates, removal, and recovery beyond safe staged-failure cleanup remain REP-07.

**Exit criteria:**

- A manual public HTTPS URL clone is validated server-side; unsupported URL forms, duplicate destinations, unsafe protocol/config behavior, missing Git, network loss, timeout, cancellation, SSD removal, insufficient space, and pin mismatch produce a clear failure and no ready partial repository.
- Work stages on the destination volume and becomes visible/registered atomically only after clone validation. Registration uses existing managed roots and catalog/index foundations; no parallel storage root or catalog is introduced, and existing Git CLI commands remain compatible.
- The Repos UI distinguishes queued/running/failed/ready acquisition from queued/running/failed/ready indexing, provides retry/cancel where supported, and accurately reports shallow history and storage destination.
- The ready repository can be browsed before and after indexing failure. Search and chat can be scoped to that repository, return no unrelated repository content, and cite contained relative file paths (and line ranges where supported). Citation opening rejects traversal and does not launch code.
- Offline restart with the SSD mounted restores repository listing, browse, index/search, and local scoped chat without network access. A disconnected/network-blocked test confirms no implicit transfer or runtime network dependency.
- Tests use disposable repository fixtures and a temporary SSD root; record exact commands/results, simulated failure coverage, network/disk effects, and a separate target-device smoke-test result or an explicit pending status.

**Dependencies:** REP-01 contract decisions; remote acquisition from REP-02; required acquisition UI pieces from REP-04; browse/index/scoped retrieval from REP-05. REP-03 is required before promoting local folder/file import as an alpha-supported acquisition method. REP-06 and REP-07 are follow-on milestones and are not prerequisites for this bounded alpha, but their install/update/removal actions must not be represented as available.

### Progress record — 2026-11-25

- Implemented in this checkout: bounded HTTPS clone request validation; asynchronous clone jobs with progress, cancel, retryable terminal state and safe staging cleanup; origin/commit validation; shallow clones into `knowledge/repos/`; repository lifecycle metadata in the existing `index/catalog.sqlite`; Repos URL-clone UI; per-repository index status/action; and local chat retrieval constrained to a managed repository path. The UI keeps scoped questions out of persistent conversation history.
- Implemented safety controls: four-host HTTPS allowlist, public-address DNS check, no redirects, Git protocol/config/helper/hook restrictions, no submodule/LFS/dependency actions, 2 GB/100,000-file cap, timeout, and exclusions for recognizable credential names/directories in repository browsing and indexing.
- Verified on 2026-11-25: `python3 -m unittest discover -s tests -v` — **873 tests passed** with localhost socket access for existing loopback fixtures; `bash -n bootstrap.sh`; `make plan`; `make content-plan PROFILE=starter`; `PATH="scripts/ui-build-tools:$PATH" ../scripts/ui-build-tools/npm run build` from `frontend/` (TypeScript and production build); and `python3 tests/ui/check_repository_alpha_browser.py` — **PASS** for the mocked clone → browse → index → scoped search/chat journey, keyboard activation, and 390 px viewport on a disposable SSD root. The fixture blocks browser requests outside its loopback server and substitutes clone/index jobs; it does not prove real-Git operation while disconnected. No upstream Git clone or physical SSD mutation was performed. The build retains the existing `import.meta` format and >500 kB chunk warnings.
- Code-level accessibility review found that the two view selectors used tab roles without implementing tab keyboard behavior. They now use a labelled native button group with pressed state and visible focus treatment. Manual screen-reader/high-contrast checks remain pending.
- Still required before REP-08 acceptance: offline restart/remount evidence; real clone network-loss and SSD-removal evidence; manual assistive-technology/high-contrast review; and target-device smoke test. These device/network checks are explicitly pending and must use non-destructive fixtures or a separately approved physical-drive smoke test. Simulated pin-mismatch and cancellation cleanup, plus incomplete-clone index exclusion, are covered by disposable-root tests.
- Remains outside this alpha: safe local Git/folder/file imports (REP-03), verified installable starter-pack entries (REP-06), VS Code/Zed handoffs, optional OpenCode handoff, and full updates/removal/recovery (REP-07).

## Dependency and status

```text
REP-01 → REP-02 → REP-03 → REP-04 → REP-05 → REP-06 → REP-07
                  └────────────── REP-08 alpha acceptance ──────────────┘
```

REP-08 is the alpha acceptance gate for the early vertical slice: REP-02 plus the required browse/index/chat and acquisition UI pieces of REP-04/05. It can be completed without waiting for the full REP-03, REP-06 or REP-07 scope, but local import, starter-pack installation, and full lifecycle support must remain clearly outside the alpha claim until their own gates pass. REP-03 follows before broad local import is advertised. REP-06 starts only after acquisition is stable and upstream verification is complete. Current synchronous local discovery/copy remains the existing behavior until its implementation milestone closes. Keep test fixtures disposable; do not use the physical SSD for destructive tests. Run the repository's required suite for implementation changes and report exact results, network/disk effects, and target-device evidence separately.

## Baseline verification — 2026-11-25

- `python3 -m unittest discover -s tests -q`: **858 tests passed** in 158.807 seconds. The suite requires temporary localhost sockets for OAuth, HTTP-download, and map-service fixtures; run it with localhost socket access. Existing Python dependency deprecation and SQLite resource warnings were emitted.
- `bash -n bootstrap.sh`: passed.
- `make plan`: passed as a read-only plan; no setup or downloads were started.
- `make content-plan PROFILE=starter`: passed as a plan; no content was downloaded.
- `PATH=.build-tools/bin:$PATH python3 scripts/check_build_toolchain.py`: passed with Node 22.23.5 and npm 11.21.2.
- `PATH=.build-tools/bin:$PATH npm run build` from `frontend/`: passed. Vite reported the existing `import.meta` format warning and a Maps chunk over 500 kB.

The initial sandboxed unit-suite attempt was blocked by the sandbox's localhost socket restriction. A subsequent localhost-enabled run passed. The shipped map-source catalog now contains a reviewed, hash-pinned Malta Shortbread source; `tests/test_map_source_catalog.py` checks offline lookup and the exact reviewed artifact identity. These are baseline checks only; they do not complete any REP milestone or verify the proposed starter-pack repositories.
