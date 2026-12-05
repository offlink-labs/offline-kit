# Mobile implementation plan

Status: planning only. All MOB milestones are pending. Each implementation PR links requirements, documents exact checks, and records device evidence separately from fixtures. The existing desktop M0–M8 roadmap retains its own scope.

## Unified product dependencies

Follow the [UP-00 decisions and parity matrix](../product/README.md). MOB-01 feasibility can run alongside planning. UPI-01 establishes shared contracts; UPI-02 aligns the frontend; UPI-03 fills desktop reader/state gaps; UPI-04 implements explicit progress/bookmark transfer; UPI-05 records paired acceptance. These are separately reviewable [delivery slices](../product/IMPLEMENTATION_PLAN.md), not implied completion of mobile milestones.

## MOB-01 — Validate iPhone and SSD feasibility

Dependencies: None. Requirements: MOB-R01–R06, R10 (feasibility only).

Build a disposable, isolated PWA probe under apps/pwa/probe with a private HTTPS test origin and narrowly scoped service worker. Bundle only the assets needed to test offline launch, encrypted SSD folder selection, fixture catalog/PDF reading, movie seeking, lifecycle, and storage measurements. Include a single-file OPFS experiment for explicit copy, hash verification, interrupted writes and deletion. This is an API feasibility experiment; production routing, catalog export, pack management, migrations and update UX belong to later milestones.

Completion: Record every MOB-01 probe case in the [device protocol](compatibility-and-validation.md#mob-01-probe-protocol), including representative multi-folder selection and temporary storage, and choose an evidence-backed SSD workflow. Record pass/fail/blocked per case and a go/no-go decision; unresolved essential SSD access or storage constraints block MOB-02. A small-fixture pass alone does not establish real-library feasibility. Production acceptance is repeated in MOB-02 through MOB-05; those implementations are not dependencies of this gate. Keep probe storage disposable and separate from the eventual production origin.

Suggested branch: `mob/MOB-01-validate-iphone-and-ssd-feasibility`.

## MOB-02 — Establish the mobile app foundation

Dependencies: 01, approved UP-00, UPI-01 contracts. Requirements: MOB-R01, R06, R09; UP-01, UP-07, UP-14, UP-20. Coordinate foundation implementation with UPI-02.

Create apps/pwa with independent package/lockfile, routing, tokens, local fonts, manifest, service worker, HTTPS preview and update prompt.

Completion: Production build installs and launches offline. Four tabs work. Updates preserve state and respect active operations.

Suggested branch: `mob/MOB-02-establish-the-mobile-app-foundation`.

## MOB-03 — Connect the shared SSD catalog

Dependencies: 02 and UPI-01 catalog/search conformance. Requirements: MOB-R02, R05, R09; UP-02–07, UP-21.

Implement schema validation and example fixtures, a desktop catalog exporter, per-root folder binding, metadata search and catalog refresh. Follow the [selection boundary and provenance mapping](storage-and-content.md); preserve publication/source-review dates and distinguish local integrity from publisher authentication.

Completion: Real per-root catalogs load together without selecting the SSD root or moving originals. Unsafe/unsupported inputs are rejected. Missing files, changed libraries and older schema versions produce actionable states. Known provenance survives export and item-details display; missing source dates and unauthenticated hashes are labeled explicitly.

Suggested branch: `mob/MOB-03-connect-the-shared-ssd-catalog`.

## MOB-04 — Open and play content

Dependencies: 03. Requirements: MOB-R03, R05.

Implement bounded text/image/PDF and compatible audio/video readers with position persistence and explicit unsupported states.

Completion: Supported formats open offline. Large-file seek, app resume and disconnection checks pass in the documented matrix.

Suggested branch: `mob/MOB-04-open-and-play-content`.

## MOB-05 — Manage selective phone storage

Dependencies: 04. Requirements: MOB-R04, R10.

Implement opt-in copies, verification, pack membership, cancellation, storage reporting, removal and restart reconciliation.

Completion: Selected items and packs open without SSD after size/hash verification. Removal reclaims tracked content while preserving originals and other pack/individual references. Quota failures, interrupted operations and restart reconciliation leave consistent state. Repeat the probe's copy/removal experiments against the production implementation.

Suggested branch: `mob/MOB-05-manage-selective-phone-storage`.

## MOB-06 — Integrate external apps

Dependencies: 04. Requirements: MOB-R07.

Add capability-detected sharing, Files fallback and documented office editor round trips.

Completion: DOCX/XLSX/PPTX workflows record receiving app, online requirements, copy behavior, exported format and final destination.

Suggested branch: `mob/MOB-06-integrate-external-apps`.

## MOB-07 — Integrate Google Drive

Dependencies: 05, 06. Requirements: MOB-R08, R10.

Implement per-file OAuth/Picker, explicit import/export, Google-native export conversion, editor links and account disconnect.

Completion: Safari and Chrome complete supported Drive operations. Offline transitions, revoked access and retry do not lose or duplicate user work.

Suggested branch: `mob/MOB-07-integrate-google-drive`.

## MOB-08 — Release the mobile beta

Dependencies: 01–07 and UPI-01–05. Requirements: MOB-R01–R10 plus all Core/Adapted rows in the unified parity matrix. Explicit supported-position/bookmark transfer is delivered in UPI-04; a catalog refresh alone does not satisfy it.

Complete accessibility/performance/recovery checks, onboarding, release manifests, AGPL source and notices, offline documentation.

Completion: Pass the [paired acceptance gate](../product/PARITY_ACCEPTANCE.md) for all required advertised contexts, including desktop integration work. Publish validated support matrix and known limitations. Distribution requires the repository's explicit release authorization. Planning approval does not make the private repo public.

Suggested branch: `mob/MOB-08-release-the-mobile-beta`.

## MOB-09 — Add specialized content readers

Dependencies: 08. Requirements: MOB-R02–R04.

Evaluate and implement EPUB, Kiwix/ZIM, offline maps and other readers in separate scoped PRs.

Completion: Each advertised type has measured storage/memory, offline reading/search, provenance and removal evidence.

Suggested branch: `mob/MOB-09-add-specialized-content-readers`.

## MOB-10 — Evaluate and deliver local AI

Dependencies: 08. Requirements: MOB-R03–R04, R10.

Benchmark browser-compatible models, then implement opt-in model acquisition, local chat and removal for viable configurations.

Completion: Report memory, storage, latency, battery/thermal behavior and device limits. Unsupported configurations get an explicit outcome without hosted fallback.

Suggested branch: `mob/MOB-10-evaluate-and-deliver-local-ai`.

## PR boundaries

Use separate worktrees for desktop and mobile. Branch from main after planning merges, or target this planning branch for stacked work. Keep mobile source and build changes in apps/pwa. Extract shared types/tokens only in a focused compatibility PR. MOB-03's desktop exporter is a separately reviewable integration slice with existing CLI behavior and checks covered.

The six specifications, proposed schema and mockups are planning deliverables. They do not authorize content acquisition, account connections, public publication, or claim hardware validation. Implementation follows the user's next requested milestone and the repository review cadence.

## Accepted Maps integration — 2026-11-15

MOB-09 map work follows the accepted [MAP roadmap](../maps/MILESTONES.md). MAP-04 can investigate device feasibility alongside MOB-01; production integration requires relevant MOB foundations and validated package contracts from MAP-02/03. MAP-05 supplies geographic search; MAP-06 GPS/routing and MAP-07 terrain/knowledge remain later scope. Keep MOB and MAP evidence separate, with explicit cross-links; no milestone is completed by this documentation update.
