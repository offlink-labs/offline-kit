# BR-00 — OFFLINK / Offline Kit brand transition

Status: **BR-00 approved 2026-11-15; BR-01 approved 2026-11-16. BR-02 shell, Home and Library/detail implemented for review. Remaining screen migrations are gated.** See [BR-02](BR_02.md).


## Approved v0.3 amendment — 2026-11-15

The product owner approved the yellow/green palette and Peridot-inspired direction. This amendment supersedes earlier yellow-selected and 6/12/18 px component guidance; the initial BR-00 screens remain historical review evidence.

| Role | Approved treatment |
|---|---|
| Identity | Yellow #F5E500 slash and sparse highlights; interim artwork unchanged |
| Signature action | Graphite #0B0B0C pill, white label, lime #D2EF8A decorative arrow orb; one native target |
| Routine actions | Compact 8 px corners; quiet/destructive variants keep their meanings; yellow primary remains available |
| Selected controls | Lime with graphite text and explicit selected/pressed state |
| Supporting surfaces | Pale green #E8F2DD, white and gray; flat accessible theme alternatives |
| Geometry | 10 px inputs, 20 px cards, 24 px large panels; buttons at least 48 px high |
| Typography | Local Poppins Medium for major headings; Lexend body and JetBrains Mono metadata |

Brand source: v0.3 PR #1 (private brand archive), commit `e6f2ff3dc8c19f83cd324f5fd768c868919efb8c`. The PR is open, not merged. `packages/ui/brand/manifest.json` pins the bundled primitive snapshot and checksum; builds never fetch the private repository. Shared executable components remain in `packages/ui`.

BR-01 implements the approved controls and supporting surfaces in an opt-in React gallery. Decorative marketing gradients and production screen layouts are deferred to their own review. Green never substitutes for success/readiness; warning/danger and recovery behavior retain independent semantic tokens. Review BR-01 before any screen migration.

## Outcome and review package

Apply OFFLINK's Industrial Precision direction to Offline Kit's existing interface: neutral surfaces, precise typography, restrained highlighter yellow, and explicit capability/recovery states. Offline Kit remains the independent software product. This package is a design proposal, not a runtime or mobile-readiness claim.

- [Interactive component gallery and three screen designs](../ui/brand-transition/index.html): Home, Library, item details; light/dark/high-contrast; wide/narrow; ready/source-unavailable; synthetic content only.
- [Review instructions and evidence](../ui/brand-transition/README.md).
- [Component contracts](../ui/brand-transition/COMPONENTS.md).
- [Proposed token values](../ui/brand-transition/review.css).

Baseline: local `offline-kit-main` commit `918eafe2f829ec814308a8d70c172a2a5d8d423e`. Uncommitted Maps work was present during review and is outside this proposal. Reconcile the then-current merged baseline before BR-01. Brand source: `offlink-brand` at d4e0963a991b80169925307eaaf83c4905e47f22 (private brand archive). This version approves direction, not final wordmark masters. No master assets have been copied into the app.

## Decisions approved at BR-00

| ID | Proposed decision | Reason / consequence |
| --- | --- | --- |
| BR-D01 | Display **Offline Kit**; OFFLINK attribution belongs in About. Keep CLI, mount paths, package names and preference keys unchanged. | Brand naming is not a storage/API migration. |
| BR-D02 | White/soft-gray light surfaces, graphite text, sparse `#F5E500` fill. Use dark text on yellow. Dark and high-contrast are first-class themes. | Removes parchment/olive app chrome without changing content artwork or map symbology. |
| BR-D03 | Retain locally bundled Poppins 500/600, Lexend and JetBrains Mono. | Brand application guide preserves Poppins/Lexend. Explicit app exception resolves brand guide's IBM Plex Mono metadata recommendation. Do not synthesize a new bold logo from text. |
| BR-D04 | Preserve Home, Chat, Search, Library, Download, Settings and Maps entry through existing flows. | “Browse” in the brand brief does not authorize navigation restructuring. Phone Saved remains distinct from Download. |
| BR-D05 | Keep functional components in `offline-kit/packages/ui`; brand masters/primitives in `offlink-brand`. | Uses existing UPI-02 foundation; no independent UI repository or new runtime dependency. |
| BR-D06 | Use a pinned, bundled export of approved brand primitives/assets, with source SHA and notices. | No private repository access or network fetch required at application build/runtime. |
| BR-D07 | Preserve status, provenance, retention, deletion, recovery and platform authority meanings. | Styling cannot imply phone copies, publisher authentication, reader support or managed continuation that is not present. |
| BR-D08 | Use responsive desktop layouts in this review; defer production phone navigation to MOB gates. | A narrow mockup is not evidence of mobile feasibility or parity. |

App type scale: headings 36/43, 26/34, 20/28 px; body 16/25; metadata 14/21; compact labels 12/18. At narrow widths, page heading becomes 28/36. Controls at least 44 × 44 CSS px. Spacing scale: 4, 8, 12, 16, 24, 32, 48 px. Proposed radii: controls 6, cards 12, large review panels 18 px; subtle borders, no ornamental shadows. Final component mapping is BR-01 work.

## Authority and documentation reconciliation

The brand repository owns identity, voice, primitive palette, master artwork, usage permissions and release history. The application owns executable semantic roles, interaction behavior, platform adaptation and evidence. JSON should be the canonical primitive source with generated CSS; app semantic aliases map those primitives to tested contexts. No runtime import from GitHub.

On approval, update `docs/ui/VISUAL_DESIGN_SYSTEM.md` to supersede its parchment/olive requirements, `docs/ui/COMPONENT_SPEC.md` and `SCREEN_SPECS.md` for accepted changes, and `docs/product/UNIFIED_UX.md` for semantic roles and the app mono-font exception. Keep historical M6/UPI evidence unchanged and label the applicable design version. BR-00 establishes the approved target; legacy production visuals remain active until their migration slice is approved.

Brand closeout before BR-03: final outlined wordmark, transparent and background-specific exports, icon at required favicon/app sizes, clear-space/size checks, explicit distribution notices, and a versioned release manifest. Current supplied wordmarks are Lato-based interim studies and the app icon is a concept. Use the existing text identity in this review. Hardware engraving/print proof and commercial launch remain separate gates.

## Requirements and acceptance

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| BR-01 | Separate accent fill, on-accent, action text, selected fill/text, focus and control borders. | Review every `--ui-accent`/`--olive` consumer; no yellow normal text on white or white text on yellow. |
| BR-02 | Preserve light/dark/contrast, forced colors, text scaling and reduced motion. | Token contrast matrix; keyboard and browser checks at 100/200% text and narrow/wide widths. |
| BR-03 | Components use shared semantic tokens and documented states. | Gallery includes default/hover/focus/pressed/disabled/busy, empty/loading/error/recovery, progress and confirmation. |
| BR-04 | Readiness is action-specific and derived from existing contracts. | Ready/source-unavailable/app-needed examples; location distinct from capability; no generic Verified badge. |
| BR-05 | Provenance remains explicit. | Unknown source-review/license/authentication values remain visible. Fixture metadata clearly identified. |
| BR-06 | No implicit online dependencies. | Block external browser requests; load bundled fonts/artwork; exercise ready/recovery offline. |
| BR-07 | Appearance changes do not change data or backend contracts. | Existing foundation, catalog, privacy/memory and affected screen regressions pass; CLI/API unchanged. |
| BR-08 | Neutral app chrome preserves semantic content colors. | Review maps, content artwork, code and warning/error distinction independently of brand accent. |
| BR-09 | Brand assets are traceable. | Manifest includes origin commit, version, filenames/checksums, notices and allowed distribution. |
| BR-10 | Review evidence is scoped accurately. | Record exact commit, browser, fixture vs production/device, command/results and known gaps. |

WCAG 2.2 AA is the implementation target: regular text 4.5:1; meaningful non-text controls 3:1. Decorative divider gray is not a sufficient input border. Keyboard focus must be visible on both yellow and neutral surfaces. Status always includes words. Accessibility conformance requires implementation testing, not token checks alone.

## Migration approach

1. Inventory existing style consumers, including `frontend/src/style.css`, screen CSS, `packages/ui/src/tokens.css` and `components.css`. Existing accent is used as text and fill, so a one-value substitution is unsafe. Change `.primary-button` foreground to on-accent rather than surface. Replace legacy olive aliases after callers migrate.
2. Implement semantic theme mapping and shared primitive variants in `packages/ui`. Keep existing preferences schema/key. Bundle approved assets under an app-owned directory with a manifest.
3. Pilot shell → Home → Library/detail, with corresponding review screenshots and regressions. Preserve existing layout/navigation unless explicitly approved in this spec.
4. Migrate Search, Chat, Download, Settings and Maps, coordinating active owners. Maps source/focus fallbacks need inspection; changing map data style is outside this brand pass.
5. Update current design docs, gather acceptance, then request release review. Roll back the coherent UI/token/asset change set to the recorded baseline if needed; no user-data/schema rollback should be required.

## Delivery and ownership

Owners below are roles; assign named people when opening implementation issues. Product owner is the final design/scope reviewer. BR-00 approval and BR-01 authorization were recorded in chat on 2026-11-15; subsequent milestones remain gated.

| Milestone | Accountable role | Dependencies | Reviewable deliverable / exit |
| --- | --- | --- | --- |
| BR-00 | Product + design | Pinned brand and app baseline | This spec, gallery and three screens; decisions approved or amended |
| BR-01 | UI engineering + design | BR-00 approved | Semantic tokens, component variants and state gallery in shared UI; contrast/interaction evidence |
| BR-02 | UI engineering | BR-01 reviewed | Shell, Home, Library/detail pilot; all themes and recovery reviewed |
| BR-03 | UI engineering + brand owner | BR-02 reviewed; approved assets | Remaining screens, attribution/notices, asset manifest and doc reconciliation |
| BR-04 | QA + product owner | BR-03 reviewed | Offline, regression, responsive/accessibility and target-device evidence; release decision |

UPI owns common capability/state vocabulary; MOB owns phone feasibility/production consumption; MAP owns map functionality; M8 owns AI quality. Brand milestones do not close their gates. Implement in focused feature branches; reconcile active changes before touching shared files. Do not mix unrelated Maps/M8 edits into a brand PR.

Implementation PR template: requirement IDs; baseline/brand SHA; affected consumers; before/after examples; commands/results; asset/license and disk/network effects; rollback; remaining manual checks. Before an implementation PR, run repository-required Python suite, shell syntax and plan checks plus affected UI builds/browser regressions using disposable fixtures. No downloads or real SSD data writes for fixture tests.

## Review decisions

Please review: (1) neutral chrome and selective yellow; (2) retained typography and navigation; (3) card/detail density; (4) dark/high-contrast treatment; (5) ready versus recovery wording. Record reviewer, date, accepted decision IDs and requested amendments here before BR-01. **Approval: BR-D01–08 and the BR-00 visual direction accepted by the product owner in chat, 2026-11-15. BR-01 authorized; BR-02–04 not yet authorized.**

BR-00 completion means the proposal is available for review. It does not mean final artwork, production accessibility, mobile parity, or application implementation is complete.

## BR-01 review

[Shared foundation implementation and evidence](BR_01.md) are ready for review. Desktop screens remain on the legacy palette.
