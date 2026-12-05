# Shared frontend foundations

The desktop app and the paired fixture review build consume these React
components, pure presentation helpers and semantic CSS tokens. A future
`apps/pwa` consumer can import the same source after its feasibility gate.
This package adds no dependency tree or runtime service.

## Tokens and preferences

`src/tokens.css` defines canvas, surface, text/muted, border/control-border,
accent/on-accent, selection, success, warning, danger, information, focus,
typography, radius and spacing roles. Light preserves the approved parchment
direction. Dark and high-contrast palettes use the same semantic roles. Text and
status color pairs are checked at 4.5:1 or better; browser/assistive-technology
acceptance is separate. Forced colors use system colors and retain outlines.

Desktop fonts remain the locally bundled Poppins, Lexend and JetBrains Mono
assets with their existing licenses. The review build imports the desktop font
declarations; it adds no remote fonts/artwork. Reader serif selection is future
reader scope, not a global interface preference.

`src/preferences.ts` owns browser key `offline-kit.presentation.v1`:

```json
{"version":1,"theme":"light","textSize":100,"motion":"system"}
```

Allowed themes: light/dark/contrast. Text sizes: 100/125/150/200 percent. Motion:
system/reduce; system reduced motion always wins. Unknown versions, fields,
values, oversized records and malformed JSON load safe defaults. Writes rebuild
the allowlisted record. Denied/quota-limited storage retains session appearance
and displays an honest persistence message. Reset appearance affects only this
record; it never calls the memory/runtime APIs. No query, file path, position,
bookmark, user name or credential is stored in this key. Preference transfer
remains deferred.

The source uses relative imports and the existing frontend's locked compiler.
The desktop Vite config deduplicates React; TypeScript resolves shared React
types against the existing frontend installation. A future independent mobile
build must apply the same single-React resolution and ship its own notices.

## Component contract

| Component | Inputs / behavior | Accessibility and limits |
| --- | --- | --- |
| Badge | Text label; neutral/ready/warning tone | Status is always text, never color alone. Does not infer readiness. |
| CapabilityStatus | Validated UPI-01 Capability; optional typed recovery callback | Shows location separately from action readiness. A phone location alone is insufficient. Platform owns fresh authority/reader evidence. |
| StatePanel | StateCode, optional title/detail and named callback | Loading/empty/no-results/cancelled use status; errors use alert. Includes visible heading and next action when supplied. No network fallback. |
| ProvenanceDetails | Optional source, license, edition, publication, review, integrity, publisher result, notice and path | Semantic definition list; unknown values are explicit. All text is escaped, not interpreted as HTML. Missing authentication is not a successful verification. |
| OperationProgress | Validated UPI-01 Operation; optional cancel/recovery callbacks | Named native progress element; indeterminate when byte total is unknown. Only measured byte values are shown. Legacy index counts appear separately as records. |
| Confirmation | Open/title/description/affected list, confirm label, cancel/confirm callbacks, busy/error | Native modal dialog; Cancel initially focused, Tab/Shift+Tab cycle, Escape cancels when idle, focus returns to trigger. Failed requests remain visible inside the dialog. Busy disables duplicate actions. It performs no deletion itself. |
| PresentationSettings | Browser presentation store | Labeled controls; storage failures announced. Works even when the desktop service is unavailable. |

`presentation.ts` provides shared category vocabulary, recovery labels,
capability/provenance mapping and operation labels. Existing desktop API strings
stay in the desktop adapter where evidence differs; this layer does not invent
new capability claims from legacy fields. Desktop FTS and browser metadata
search remain distinct supported modes. The fixture review uses UPI-01 metadata
search; it is not the production desktop search implementation.

## Review and checks

With the existing frontend dependencies available:

```bash
python3 scripts/check_ui_foundations.py
cd frontend
npm run build
node node_modules/vite/bin/vite.js build --mode review
```

`dist` is the shipped desktop build; `review-dist` is a separate synthetic
review build. The latter has no service worker, file grants, OPFS, content
downloads or state transfer. Do not deploy it as the mobile app.

Browser checks require an existing Playwright/Chromium installation and run
from a disposable source copy with both builds present:

```bash
python3 tests/ui/check_foundations_browser.py --output /tmp/upi02-evidence
```

The runner starts only its own loopback fixtures, refuses occupied ports,
blocks external browser requests and shuts down its own processes. No real SSD
or app handoff is exercised. See the product UPI-02 evidence for results and
remaining manual/device gates.

## BR-01 — opt-in OFFLINK foundation

BR-00 was approved on 2026-11-15. [BR-01 implementation and review evidence](../../docs/product/BR_01.md) add `offlink-tokens.css` and `primitives.tsx`. `tokens.css` still defaults to the original values in `legacy-tokens.css`; the OFFLINK theme requires `data-brand="offlink"` on the document root, plus the existing `data-theme` preference. Desktop screen adoption awaits BR-02 review.

Import `Button`, `FilterChip`, `SearchField` and `ContentCard` from `src/primitives`. Button accepts native button props plus `variant`, `busy` and `busyLabel`; its default type is button, and busy forces disabled to prevent duplicate activation. FilterChip requires controlled `selected`. SearchField requires `label`, `value`, `onChange` and `onSearch`, with optional `disabled`, `busy`, and `description`; explicit submit never causes a network request inside the component. ContentCard requires `title`, `metadata`, a contract-valid `capability` and `onInspect`; it never opens/deletes a file itself.

Semantic roles: `--ui-accent-fill` + `--ui-on-accent` for primary controls; `--ui-action-text` for text actions; `--ui-selected` + `--ui-selected-text` for selected controls. Decorative `--ui-border` and meaningful `--ui-control-border` differ. Existing `--ui-accent` remains compatibility text color, **not** the yellow fill. Migrate old accent callers before enabling the theme on screens.

All OFFLINK component style overrides are root-scoped. Existing component contracts remain; Badge adds a danger tone, StatePanel carries `data-state`, and Confirmation exposes `aria-busy`. The production build excludes the separate `frontend/brand-review.html` entry.

## Approved v0.3 component refinement

See brand PR #1 (private brand archive). Signature buttons use graphite/white with a decorative lime arrow; selected controls use lime; supporting surfaces use pale green. Routine buttons retain 8 px corners; inputs 10 px, cards 20 px, panels 24 px. `Button variant="signature"` and `Surface tone="tint"` are shared opt-in components. Root `data-brand="offlink"` is required; existing production screens remain legacy. Palette approval does not approve screen migration.

## Scoped screen adoption (BR-02)

`scoped-themes.css` is generated from `offlink-tokens.css` and `legacy-tokens.css` with `python3 scripts/generate_scoped_themes.py`; CI/review can use `--check`. An element with `data-brand="offlink"` receives approved tokens and component styles while root presentation preferences remain authoritative. `data-legacy-surface` restores the legacy palette inside Library for embedded Maps. Avoid nesting future shared components beneath that boundary without checking selector isolation. Root opt-in remains supported for the BR-01 gallery. No preference schema or stored value changes.
