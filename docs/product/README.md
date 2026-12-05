# Unified product planning — UP-00

Status: acceptance baseline adopted by merged PR #30, 2026-11-14. [UPI-01 shared contracts and catalog bridge](UPI_01.md) merged in PR #31. This package defines work and evidence requirements; it does not claim mobile implementation or cross-platform acceptance.

OFFLINE-KIT is one product with desktop and mobile implementations. Common tasks must preserve content identity, provenance, action meanings, privacy and recovery outcomes. Layout, storage engines and optional device capabilities can differ when the difference is explicit and tested.

## Read in this order

1. [Parity matrix](PARITY_MATRIX.md): capability targets, current gaps and owners.
2. [Shared contracts](SHARED_CONTRACTS.md): frontend/service boundaries, identity mapping, state and compatibility.
3. [Unified UX](UNIFIED_UX.md): common journeys, vocabulary, components and platform variants.
4. [Parity acceptance](PARITY_ACCEPTANCE.md): reproducible scenarios, evidence and release gates.
5. [Delivery plan](IMPLEMENTATION_PLAN.md): desktop, mobile and integration slices.
6. [UPI-02 foundation slice](UPI_02.md): shared UI, desktop adoption, paired fixture evidence and remaining mobile gates.

The desktop [SPEC](../SPEC.md), [privacy contract](../UI_PRIVACY_AND_RETENTION.md) and [mobile storage proposal](../mobile/storage-and-content.md) remain applicable. These documents propose additions and explicitly identify required migrations; they do not silently replace existing CLI/API behavior or desktop privacy defaults. Contract conflicts must be resolved in the owning implementation slice before code relies on them.

## Baseline reconciliation

- Planning starts at merged main `394c675db33f6819bb8d2ff0031d2d3fb1b118e4`, the merge of PR #28. Its desktop runtime is the private v1.3.0 baseline; the PR added mobile plans, concepts and a proposed export schema.
- The separate desktop branch was rechecked at `b298f49` (including `63b5511` retrieval/synthesis work) with additional active M8 edits. It changes retrieval/evaluation, indexing and UI-memory behavior. Its local results record 19/19 supporting-context retrieval checks, while synthesis/answer correctness, human review and the seven-day M1 trial remain failed/pending. These observations are not a merged-main status update or authorization to copy that work into this PR.
- Reconcile the then-merged M8 state before UPI-01 changes catalog mapping or UPI-03 changes UI memory. Record the desktop commit in contract evidence; do not infer parity or AI quality from the existing desktop test count.
- Existing desktop design documents may retain historical Proposed labels. Matrix statuses distinguish implemented baseline behavior from new parity requirements and unperformed device checks.

## Product decisions proposed for adoption

These are concrete defaults for review in this planning PR, not unresolved implementation assumptions. Merging this package adopts the target scope; it does not authorize every implementation milestone or public release.

| Decision | Baseline | Consequence |
| --- | --- | --- |
| D-01 Common reading | UTF-8 TXT/Markdown, PNG/JPEG, unencrypted PDF, MP3, and MP4 with H.264 video/AAC audio are initial parity targets. MIME, byte/dimension limits, codec variants and actual device support must be recorded by MOB-01/04. | A target that fails feasibility blocks its affected production scope until an explicit scope revision; it is not automatically advertised. Built-in reading and native handoff are separate capabilities. |
| D-02 Search | A common metadata mode with defined fields/filter/order semantics is required. Desktop full-text/semantic modes remain labeled extensions. | Desktop may need an additive metadata mode; existing search defaults and CLI remain compatible. |
| D-03 Continuity | Explicit export/import of supported built-in reading positions and bookmarks is required before claiming unified core beta parity. Automatic sync and chat-history transfer are deferred. | Add UPI-03/04 desktop-state and integration work; native readers without callbacks cannot claim managed-position parity. |
| D-04 Privacy | Position/recent activity has a 90-day default retention, configurable from 1–3650 days; auto-save off prevents new automatic activity persistence. Explicit bookmarks persist until user deletion. Phone copies have a separate lifecycle. | Desktop state remains SSD-local; mobile state is phone-local. Clear activity removes positions/recents; Delete memory includes bookmarks with a named preview. No source/copy deletion follows from memory cleanup. Existing desktop deletion behavior remains covered. |
| D-05 Design | One semantic vocabulary/token system and shared common components where behavior matches; platform navigation and access mechanisms may differ. | Neither identical tab counts nor a wholesale desktop rewrite is a parity requirement. |
| D-06 Backend | Versioned domain contracts and conformance fixtures across FastAPI/SQLite and browser adapters. | No default LAN server, shared cloud database or phone dependency on the Mac. |
| D-07 Extensions | Provisioning, Git/system operations, full-text/semantic search and desktop AI remain scoped extensions. Drive starts as a mobile extension; specialized mobile readers and local AI retain MOB-09/10 gates. | Extensions cannot silently become prerequisites for common offline tasks. |

Hardware/API limits remain evidence gates, not unmade scope decisions. Performance limits must be measured before claims; no untested latency, zero-copy or perpetual-storage promises are introduced.

## Completion boundary

UP-00 delivers a reviewable matrix, decisions, contracts, UX states, acceptance scenarios and dependency plan. Implementation evidence is initially not run. MOB-01 can investigate feasibility alongside contract planning. MOB-02 production work requires an approved UP-00 baseline and a successful MOB-01 decision. Complete each implementation slice and request review before starting the next unapproved slice, following AGENTS.md.

## Accepted Maps integration — 2026-11-15

The product owner accepted the [mapping pivot](../maps/README.md). Maps is a scoped extension with a desktop viewer/package P0 and phone/search P1; it does not become a prerequisite for existing unified-core parity. The three capability layers share package identity, provenance, readiness and removal meanings across platforms. MAP-01–07 own implementation and device gates; UPI owns compatibility of any shared contract changes. Existing acceptance records retain their original scope.

## Brand transition review — BR-00

The [OFFLINK transition proposal](BRAND_TRANSITION.md) adds a review-only component/state gallery and three representative screen designs. Decisions and production implementation remain pending review; existing UPI/MOB/MAP gates are unchanged.

BR-00 direction and BR-01 shared themes/components are approved. [BR-02 desktop migration](BR_02_CONTINUATION.md) is visually approved on 2026-11-17 across all six tabs and embedded Maps controls. Screen-reader and target-device acceptance remain before release; phone migration remains separate.
