# BR-00 design review

Status: proposed for review, 2026-11-15. No production frontend/package files changed.

Open [index.html](index.html) in a browser directly from this checkout. It uses only relative local CSS, JavaScript and the application's existing bundled fonts; no server, package installation, API, downloads or network access is needed. Keep the files in the checkout so font paths resolve. The screenshots below are convenient static alternatives.

## What to review

1. Select **01 Home**, **02 Library**, **03 Item details**, or **Component gallery**.
2. Compare Light, Dark and High contrast; Desktop and Narrow (390 px); 100% and 200% text.
3. Change Scenario to SSD unavailable. Opening actions become disabled; catalog context remains visible with explicit recovery.
4. Try local title search, filters and item cards. Gallery includes simulated progress cancellation and a native confirmation dialog. Non-covered navigation/actions give explicit preview feedback. No real files or user activity are touched, and no settings persist.
5. Review [proposed decisions and milestone gates](../../product/BRAND_TRANSITION.md) and [component contracts](COMPONENTS.md).

Narrow mode is responsive desktop design, not a claim of mobile production support. All item metadata, storage, service and connection states are synthetic. The typed product identity and simple slash treatment are provisional; no unfinished OFFLINK wordmark is represented as a final asset.

## Screen designs

- Home — light, dark, high contrast.
- Library — light.
- Item details — light, narrow / source unavailable.
- Component/state gallery — light.

## Verification recorded

`node --check docs/ui/brand-transition/review.js` passed.

`node docs/ui/brand-transition/check-review.cjs` uses an existing Playwright installation. If not available to normal module resolution, set `BR00_PLAYWRIGHT` to the installed module's absolute directory; do not install/download to run this review automatically. It uses an installed Chromium, blocks non-file browser requests, and writes only this directory's evidence files plus temporary browser profile/cache. The initial sandboxed Chromium launch was prevented by macOS process permissions; the same check ran successfully with elevated process-launch permission.

[checks.json](evidence/checks.json) records Chromium 151.0.7922.34 and:

- 48 layout combinations: 4 views × 3 themes × 2 widths × 2 text sizes; no frame horizontal overflow.
- 24 theme color-pair checks passed their stated thresholds (regular text 4.5:1, controls/focus 3:1). This is selected token-pair coverage, not full accessibility conformance.
- Three local font-family loading checks passed; no JavaScript errors or external browser requests.
- Home search → filtered Library; unavailable source disables opening and presents recovery feedback.
- Simulated progress cancellation; dialog initial Cancel focus and Escape closure.
- Rendered screenshots captured; Home and narrow recovery visually inspected during authoring.

Not run: full application regression/build suite (production code unchanged), screen-reader/OS forced-colors validation, physical M1/iPhone acceptance, production data/backend integration. No mobile or application behavior is certified by this prototype. Production BR milestones require their own full evidence.

## Feedback and approval

Review neutral/yellow balance, text hierarchy, card density, theme treatment and recovery wording. Record approved decision IDs or amendments in BR-00. The spec intentionally leaves approval pending; creating this review does not authorize BR-01 implementation or deployment.
