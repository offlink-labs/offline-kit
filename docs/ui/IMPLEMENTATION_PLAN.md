# UI implementation plan

**Unified product coordination:** follow the [UP-00 matrix](../product/PARITY_MATRIX.md), [shared frontend/service contracts](../product/SHARED_CONTRACTS.md) and [delivery slices](../product/IMPLEMENTATION_PLAN.md). Existing M6 acceptance is the desktop baseline, not proof of new mobile parity. UPI-02 owns frontend alignment; UPI-03 covers desktop managed-reader/state gaps.

**Status (2026-11-13):** D1–D6 implemented; six-tab production-browser evidence recorded; user visual approval recorded; post-redesign M1 normal-use validation passed, including automatic Ollama installation and offline cited Chat; accessibility/privacy and service/job/app recovery passed; all three disposable scenarios and restoration passed on the M1; validation and final local code review complete; this delivery closes M6 on merge
**Parent milestone:** M6 — Local browser UI and mobile-ready service in [the root implementation plan](../IMPLEMENTATION_PLAN.md).

The tracked read-only search slice has evidence in [READ_ONLY_ACCEPTANCE.md](READ_ONLY_ACCEPTANCE.md). Current integration and remaining gates are tracked in [M6_ACCEPTANCE.md](M6_ACCEPTANCE.md). Acceptance validation and [final local code review](M6_FINAL_REVIEW.md) are complete; this delivery closes the milestone on merge.

## Required M6 workstream — UI design completion

Added 2026-11-12 at the user's direction. Complete the six-tab experience against the [six wireframe acceptance targets](wireframes/2026-11-12/README.md) before M6 sign-off. This work belongs to M6, not M7. The earlier four-tab UI (Library, Downloads, Chat, Settings) supplied the functional foundation. D1–D6 now implement all six destinations; visual approval was recorded on 2026-11-13; native hardware acceptance remains separate. The previous 85% estimate describes functional progress only, not design completion or combined M6 completion.

The images define layout, hierarchy, navigation, and component presentation. Use exact tokens and locally bundled fonts from [the visual design system](VISUAL_DESIGN_SYSTEM.md); generated font/icon variations are not new design tokens. Sample titles, counts, storage values, paths, and readiness are illustrative: replace them with actual API/catalog state, or honest empty/unavailable states. Do not ship sample content as user data. The root specification, privacy contract, and accessibility requirements take precedence over any incidental image detail.

### Delivery slices and acceptance targets

| Slice | Target | Required result |
| --- | --- | --- |
| D1 — Shared shell (Phase 1) | All six images | Persistent desktop sidebar with Home, Chat, Search, Library, Download, Settings in that order; selected state; compact local readiness; parchment surfaces, olive accents, approved typography, spacing, borders, and restrained cards. Collapse to a labeled menu on narrow windows. |
| D2 — Home (Phase 2) | Home | Prominent local search, seven activity shortcuts, recent-item and Ready offline shelves, compact storage/readiness summary. Shelves use real catalog/activity data; absent history has an honest empty state and respects auto-save/retention settings. Shortcuts route to implemented views, filtered content, or explanatory setup states. |
| D3 — Search (Phase 2) | Search | Separate Search destination with type/readiness/source filters, readable results, provenance and location, metadata-only labels, and open/details actions. Google handoff is distinct, explicitly requires internet, and sends a query only on user action. |
| D4 — Library (Phase 2) | Library | Search within Library; All, Docs, Repos, Maps, Apps, Kiwix, Read, Music, Movies, Games filters; cover/placeholder grid; selected-item detail panel with provenance, readiness, open/locate or setup actions. Staged installers remain distinct from installed apps. Narrow layouts stack details without clipping. |
| D5 — Chat and Settings (Phase 3) | Chat, Settings | Chat has conversation list, new-chat action, model selector/readiness, spacious message area, composer, local-only explanation, and memory status/link. Settings has optional display name, model selection/status, storage/catalog diagnostics, auto-save, global retention, and scoped memory/reset controls. App paths and installed-app detection are configured under Library → Apps. Preserve existing citations, history/deletion, and confirmed changes under the approved privacy contract. |
| D6 — Download (Phase 4) | Download | Registered-pack list and selected plan-preview panel show source, edition, rights, size, freshness, destination, storage impact, and verification. Review precedes explicit confirmed transfer; provide progress, cancel, retry, and failure/verification states beyond the pictured pre-transfer state. Missing required source/license information or connectivity cannot appear ready to transfer. |

These slices preserve existing search, preview, download/index jobs, chat citations, and memory behavior. Viewer/player/game implementations and unsupported integrations are not implicitly added by a card or shortcut: follow [app integration contracts](APP_INTEGRATIONS.md), report support accurately, and retain existing deferred decisions. User-facing model/app configuration shown in the targets is required; a visual placeholder alone does not complete it.

### Design completion gate (Phase 5)

**D1/D2 progress (2026-11-12):** Shared sidebar and Home are implemented with real API-backed shelves, local readiness, retained recent-item history, and narrow navigation. See [implementation screenshots and checks](evidence/m6-home-sidebar/README.md). Fixture validation has passed. The user approved the shared sidebar/Home design in chat before authorizing D3/D4; target-M1 rechecks subsequently passed; see the final M6 acceptance record.

**D3/D4 progress (2026-11-12):** Search and Library now implement their wireframe layouts, categories/readiness/source filters, provenance, safe open/locate/setup actions, and an explicit Google handoff. See [screenshots, API scope, and validation](evidence/m6-search-library/README.md). User visual approval was subsequently recorded on 2026-11-13; target-M1 rechecks subsequently passed; see the final M6 acceptance record. D5/D6 subsequently implemented on 2026-11-13; see the progress entry below.

**D5/D6 and consistency pass (2026-11-13):** Chat, Settings and Download now implement their target layouts and real local controls. Search/Library hierarchy, detail width and readiness badges were refined. All six tabs have desktop/narrow screenshots, comparison notes and disposable-fixture regression evidence in [six-tab design completion](evidence/m6-design-completion/README.md). Installed-model/app-path preferences are persisted on the SSD; download review, job lifecycle and memory confirmations are exercised without real transfers or launches. User visual approval, including the Library top-alignment correction, was recorded on 2026-11-13. Native target-M1 and disposable recovery checks subsequently passed; final code review/merge remains.

- [x] D1–D6 implemented, covering all six destinations and the shared shell.
- [x] Capture the production UI against disposable, synthetic catalog/history/model/job fixtures at a 1536 × 1024 desktop viewport for each tab. Store screenshots and per-tab comparison notes with acceptance evidence; no personal content or prompts in Git.
- [x] Review each screenshot against its linked wireframe for navigation, hierarchy, spacing, typography, color, cards, panels, and action placement. Record differences and obtain user review of material deviations; generated raster artifacts do not require pixel-perfect reproduction.
- [x] Exercise controls and loading, empty, unavailable, error, and progress states; screenshots alone do not prove behavior. Confirm real-state rendering and no hard-coded sample readiness or counts.
- [x] User-reported M1 keyboard, VoiceOver, 200% zoom/narrow layouts, Reduce Motion/Increase Contrast and Safari privacy/no-store checks passed. Offline cited Chat, service recovery, canceled/failed jobs and missing-app fixture checks also passed.
- [x] Record per-tab visual review, fixture regression evidence, current hardware limitations and user design acceptance in [M6 acceptance](M6_ACCEPTANCE.md).
- [x] Record post-redesign target-M1 normal-use results: Home, Search, Library, Download and Settings passed; automatic Ollama installation, runtime readiness and offline Chat with citations subsequently passed (user report, 2026-11-13).
- [x] Record M1 missing model, catalog and SSD-root failure/restoration using [the recovery fixture](M6_RECOVERY_CHECKS.md): all three passed by user report.
- [x] Complete final local code review and checks; two findings fixed, 181 Python tests and four browser suites passed. See [review](M6_FINAL_REVIEW.md).
- Delivery closure: this reviewed change closes M6 on merge (user authorized commit and merge).

Track functional delivery, design delivery, and target-hardware acceptance separately. Do not reuse the historical 85% figure as combined milestone completion. M7 retains portability, backups, rebuild, and release-hardening work.

## Phase 0 — Reconcile contract
Inspect the mounted OFFLINE-KIT tree and the tracked repository before implementation. The tracked repository now contains the local browser dashboard and FastAPI API; the projects directory is ignored by Git, so verify any existing local project separately. Confirm API/data contracts, app launch constraints, and the approved [privacy, memory, and retention contract](../UI_PRIVACY_AND_RETENTION.md), then resolve office suite, map viewer and media support. Use the stack in [Technical architecture](TECHNICAL_ARCHITECTURE.md); document any evidence that calls for changing it.

Gate: source-of-truth paths, API responsibilities and dependencies are explicit; no unsupported feature is represented as working.

## Phase 1 — Frontend shell and local delivery
Add tracked React + TypeScript source under frontend/ and a lockfile. Build static assets with Vite. Serve the built bundle from the tracked FastAPI application on loopback; do not require Node.js at runtime. Bundle the approved Poppins, Lexend and JetBrains Mono font assets locally with their license notices. Implement the parchment tokens, navigation, responsive shell, keyboard focus and loading/empty/error patterns.

Gate: a production build loads with network disconnected and has no remote runtime asset requests.

## Phase 2 — Catalog and search
Connect existing SQLite/FTS catalog through local API. Implement Library filters, results, item details and provenance. Expose metadata-only/unsupported-format limits. Add Home shortcuts/shelves backed by real catalog state.

Gate: local search/browse works offline; paths are safe; missing/unsupported states are accurate.

## Phase 3 — Local chat and model settings
Connect configured local model service. Display readiness and recover from missing service/resource limits. Keep requests local and implement the approved auto-save, 90-day default retention, no-store response, confirmation, deletion, and source-file-preservation behavior from the [privacy contract](../UI_PRIVACY_AND_RETENTION.md).

Gate: chat works disconnected and reports missing service/model without crashing.

## Phase 4 — Downloads and app handoffs
Show registered plans/Kiwix editions, provenance, license, size and network needs. Add explicit confirmation, progress, cancel/retry and verification using existing bounded download behavior. Implement safe launch for agreed apps; installation remains user-directed.

Gate: no network action without explicit user action; no app installation or repository execution is implicit.

## Phase 5 — Hardening and review
Validate accessibility, resizing, offline operation, missing SSD/app/model, and failure states. Run existing tests and UI-specific tests in temporary/fake-SSD setup. Update M6 acceptance evidence with exact results and hardware limitations. Open focused PR and wait for review.

Gate: evidence matches root implementation plan. Mockups/docs do not count as completion.

## Deferred decisions
Specific office suite and its verified launch behavior; reader/audio/video/map viewer boundaries; precise API schemas and streaming protocol after reviewing the tracked backend; cross-device support beyond Mac-first UI.

## Accepted Maps integration — 2026-11-15

Deliver the Maps viewer and package UI through [MAP-01–03](../maps/MILESTONES.md), preserving the completed M6 scope and evidence. Reuse current components where compatible and coordinate shared vocabulary/capability changes with UPI. MAP-05 adds geographic search; MAP-04 validates phone layouts and storage on devices. No historical UI acceptance implies a Maps pass.

## Responsive frontend amendment — 2026-11-18

The [RWD review and contract](../ui/RESPONSIVE_REVIEW.md) defines the accepted
phone/tablet layout changes. RWD-01/02/03 cover responsive navigation, persistent
connection information and compact Chat. RWD-04/05 implement compact detail and
download flows with state-preserving Back navigation. Desktop fixture evidence does not close mobile production or
physical-device gates.
