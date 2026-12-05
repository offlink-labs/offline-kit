# OFFLINE-KIT UI and design system

Start with the [screen specifications](SCREEN_SPECS.md) for current layouts and interactions. The [SSD rollout record](OFFLINK_ROLLOUT.md) documents the earlier packaged release and its verification.

These documents define the product experience and visual system for the OFFLINE-KIT local browser UI. The six-tab UI and its documented M6 acceptance evidence are implemented. Screen-level TBDs have been resolved; optional app integrations and their disconnected acceptance remain tracked separately in [App integration contracts](APP_INTEGRATIONS.md).

## Documents

- [Music integration specification](../music/README.md): Library Music workspace, persistent player and acceptance plan; first PCM WAV slice implemented, full alpha gates open.

- [Product brief](PRODUCT_BRIEF.md)
- [Information architecture](INFORMATION_ARCHITECTURE.md)
- [User flows](USER_FLOWS.md)
- [Visual design system](VISUAL_DESIGN_SYSTEM.md)
- [Component specification](COMPONENT_SPEC.md)
- [Screen specifications](SCREEN_SPECS.md)
- [App integration contracts](APP_INTEGRATIONS.md)
- [Technical architecture](TECHNICAL_ARCHITECTURE.md)
- [Privacy, memory, and retention contract](../UI_PRIVACY_AND_RETENTION.md)
- [Accessibility and responsive design](ACCESSIBILITY_AND_RESPONSIVE.md)
- [Implementation plan](IMPLEMENTATION_PLAN.md)
- [Historical M6 wireframes](wireframes/2026-11-12/README.md)
- [M6 integration and design acceptance](M6_ACCEPTANCE.md)
- [Read-only slice acceptance](READ_ONLY_ACCEPTANCE.md)

## Authority and status

The root [product and technical specification](../SPEC.md) defines system-wide requirements, including offline behavior, provenance, storage safety, local service binding and CLI compatibility. The root [implementation plan](../IMPLEMENTATION_PLAN.md) defines milestone status and release gates. This folder specializes the user-facing UI and must not override those contracts.

Status: **Six-tab UI implementation, visual review, M6 acceptance, and the 2026-11-18 design-system alignment pass are complete.** The accepted [visual design system](VISUAL_DESIGN_SYSTEM.md) is reflected in the frontend tokens, shared layout, typography, and primary controls. The production build passed, and desktop/narrow viewport review found no horizontal overflow in all six views. The latest [Library reference review](LIBRARY_REFERENCE_REVIEW.md) records the actual-app comparison and M1 bundle verification. Historical M6 screenshots and verification remain recorded in the [M6 acceptance record](M6_ACCEPTANCE.md). Optional app integrations remain open only where listed in [App integration contracts](APP_INTEGRATIONS.md).

## Agreed direction

The current desktop UI uses a rounded top navigation bar, split introductions, pale supporting panels and graphite actions with lime accents. Home and Library offer card and table views. The [screen specifications](SCREEN_SPECS.md) describe the workspace through PR #50. Search spans the OFFLINE-KIT catalog. Google web search is an explicitly online handoff and must be labeled as such. Make offline readiness understandable without turning the experience into a system dashboard.

## Accepted Maps integration — 2026-11-15

The [accepted Maps direction](../maps/README.md) extends the UI roadmap. Interactive maps are pending MAP implementation; M6 acceptance describes its delivered scope. Follow [Maps design](../maps/MAP_DESIGN.md) and the integration additions in information architecture and screen specs. Acceptance of the direction does not establish rendering, phone support or navigation release readiness.

## OFFLINK brand transition proposal

Review the [BR-00 specification](../product/BRAND_TRANSITION.md), [interactive designs](brand-transition/index.html), and [review guide](brand-transition/README.md). This proposal does not yet supersede the existing visual acceptance baseline.

BR-00 direction and BR-01 shared themes/components are approved. [BR-02 desktop screen migration](../product/BR_02_CONTINUATION.md) was visually approved on 2026-11-17 across all six tabs and embedded Maps controls. Screen-reader and target-device acceptance remain before release; phone adoption is separate.

## Responsive P1 — 2026-11-18

The [responsive review](RESPONSIVE_REVIEW.md) records prioritized findings, the
accepted P1/P2 requirements and validation limits. P1 updates navigation, shared
connection status and Chat in the desktop frontend. P2 now adds compact detail and download choose/review flows. Physical
mobile-device acceptance remains open. Earlier M6/BR evidence is historical.
