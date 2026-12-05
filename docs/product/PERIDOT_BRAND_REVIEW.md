# Peridot reference study — proposed BR-00 / BR-01 updates

**Approved by the product owner on 2026-11-15.** Historical proposal details below are superseded by the approved amendment in [BR-00](BRAND_TRANSITION.md). Brand publication: PR #1 (private brand archive). BR-01 implements shared components only; screens remain gated.


Status: visual proposal. The product owner requested adding yellow/green alongside white, black and gray to the branding. The exact values and component treatment below are prepared for review; the approved shared implementation has not been changed by this study.

Reference reviewed: [Peridot home](https://peridotapp.framer.website/) and [features](https://peridotapp.framer.website/features), 2026-11-15. Observations are from rendered desktop/narrow layouts, not a source-code or accessibility audit. The site uses dark capsule CTAs with a green circular arrow, soft green/yellow backgrounds, large rounded panels, floating UI demonstrations, restrained secondary controls and generous whitespace. These are design observations; the study does not reuse its assets, logo, illustrations, copy or code.

[Interactive source study](../ui/brand-transition/peridot-study/index.html). A standalone offline export is available locally at `/Volumes/OFFLINE-KIT/planning/brand-transition/peridot-study/review.html`. It includes an Established/Proposed direction switch, four views, three themes, narrow layout, 200% text and unavailable-source scenarios. Established is a reconstruction of BR-00 layout with the recent BR-01 primary-button treatment, not a production screenshot. The new screens are HTML design studies, not migrated React screens.

## Proposed brand palette

| Color | Value | Intended role |
| --- | --- | --- |
| Highlighter yellow | `#F5E500` | Existing identity accent/slash; deliberate highlights |
| Lime | `#D2EF8A` | New brand accent: action orb, selected navigation/filter fill |
| Pale green | `#E8F2DD` | Supporting surface tint; illustration/feature backgrounds |
| White | `#FFFFFF` | Main light surface |
| Graphite | `#0B0B0C` | Core text and primary CTA background |
| Charcoal | `#2B2F34` | Dark surfaces and primary hover |
| Cool gray | `#D6D8DC` | Decorative borders, dividers, neutral surfaces |

Exact lime/tint values are original proposed choices inspired by the reference, not sampled claims about its CSS. Body copy and icons on lime/yellow use graphite; white text belongs on graphite. Meaningful input boundaries retain the darker control-border token. Brand lime is not the success state: readiness remains independently validated and expressed in text with semantic green. Warning amber and destructive red remain functional colors.

Marketing can use a soft pale-green-to-pale-yellow atmosphere. In the app, limit this to a small Home introduction or illustrative content area; reading surfaces, search results, dialogs and map UI remain calm neutral surfaces. No gradient logo or animated background. A subtle Home wash is included as an explicit optional visual decision; choose a flat tint if it feels too decorative.

## BR-00 amendments proposed

| Area | Established direction | Proposed update |
| --- | --- | --- |
| Palette | Neutral chrome, highlighter yellow accent | Add lime + pale-green supporting tint, retaining exact existing yellow |
| Action hierarchy | Yellow primary buttons | Graphite signature CTA with lime circular directional affordance; smaller area of strong color |
| Surfaces | Uniform thin-bordered cards | Soft-gray outer workspace, white inset working surface, 20 px cards and 24 px major panel radius |
| Typography | Poppins headings / Lexend body | Retain families; use Medium 500 on major headings, tighter tracking and generous line spacing; no marketing-sized headings inside app |
| Navigation | Yellow selected background | Lime selected capsule with explicit current-state semantics; platform structure unchanged |
| Illustration | Neutral type placeholders | Restrained pale-green/yellow placeholders where no licensed cover exists; never recolor real content/maps |

BR-D01 naming, app independence, privacy, capability vocabulary, platform gates and component ownership remain. Amend BR-D02 for palette/action treatment and BR-D03 only for heading-weight emphasis. Do not replace existing acceptance evidence.

## BR-01 implementation proposal

1. Extend primitive tokens in `offlink-brand` with lime/tint and document neutral-to-accent balance. Keep yellow unchanged. Document the optional brand background treatment separately from logo usage.
2. Add application semantic tokens for signature-action background/foreground/accent, selected navigation, supporting tint and contextual radii. Keep these distinct from success/warning/error and ordinary control roles.
3. Add a **signature** button treatment for the principal action. A circular arrow is part of the same button, decorative to assistive technology, not a second target. Use a right arrow for in-app progression; reserve northeast arrows for actual external navigation. Routine Save/Cancel/destructive controls stay compact; do not put an orb on every button.
4. Keep 48 px minimum primary height and 44 px compact controls. Keyboard focus, disabled/busy, hover/pressed, long labels, high contrast and reduced motion retain BR-01 contracts. Selected chips remain explicitly pressed/current.
5. Prototype the 20/24 px surface radii as context variants; do not globally round every input/modal/table or change platform layout contracts.
6. Verify contrast on every new pairing, theme overrides, no color-only state, text scaling and offline assets. Review component changes before screen migration.

## What not to carry over

Do not import health claims, synthetic social proof, lifestyle imagery, floating phone mockups, large animated headings or heavy blur into the working UI. Peridot is a marketing reference; its illustration hierarchy is useful for an OFFLINK landing page, while the app needs stable layouts and high information density. No new onboarding, connectivity assumptions or phone capabilities follow from a visual change.

## Handoff to the brand repository

Proposed follow-up files in `offlink-brand`: `brand/color-system.md` (new accents/roles); `brand/typography.md` (app weight guidance); `applications/offline-kit.md` (signature action, neutral working surfaces); `design-system/tokens.json` + generated CSS (single canonical primitive source); CHANGELOG for the palette expansion. `brand/logo-usage.md` should clarify that the existing yellow slash remains the default pending a separate logo decision. No remote brand-repository changes were made in this study.

## Review evidence and limits

- Rendered Home and component comparison inspected; screenshots: Home, components.
- 12 narrow 390 px / 200% text combinations (four views × three themes) reported no frame horizontal overflow; [results](../ui/brand-transition/peridot-study/checks.json).
- JavaScript syntax checked. This is not production component acceptance or a full accessibility audit. Existing BR-01 tests are not reused as evidence for these proposed new tokens.
- The review export embeds local licensed fonts, uses synthetic content, and performs no application data/network actions. The temporary preview server exposed only the isolated export directory.

Next review: approve/refine the exact palette, signature button, and optional Home wash. Then apply the scoped brand documentation/token updates and BR-01 component refinement; screen migration remains BR-02 work.
