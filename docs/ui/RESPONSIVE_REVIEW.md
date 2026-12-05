# Responsive layout review and implementation

Date: 2026-11-18. Scope: `frontend/` in `offline-kit-main`.

## Review and priorities

The existing frontend already uses responsive grids, container queries, wrapping
controls and large touch targets. The main gaps concern task flow after columns
collapse. This review is based on source inspection; validation of the P1/P2 changes
is recorded separately below.

| ID | Priority | Finding | Required behavior | Status |
|---|---|---|---|---|
| RWD-01 | P1 | A 200px sidebar consumed tablet portrait content width until 760px | Collapsible labeled navigation through 1020px; persistent sidebar above it; Escape returns focus to Menu | Implemented; fixture validation below |
| RWD-02 | P1 | Narrow navigation hid shared drive/catalog/storage status | Drive and catalog state always visible; expandable storage details; unavailable values never presented as ready | Implemented; fixture validation below |
| RWD-03 | P1 | History precedes Chat and fixed minimum heights push the composer down | Collapsible history in compact content widths; reachable composer and bounded message scrolling in short viewports | Implemented; fixture validation below |
| RWD-04 | P2 | Library/Search details stack after the results | Phone detail view with Back preserving filters and list position; side-by-side details when space allows | Implemented; P2 fixture validation below |
| RWD-05 | P2 | Download plan stacks below the complete pack list | Phone Choose pack → Review plan flow preserving selection; wide two-pane presentation | Implemented; P2 fixture validation below |

## P1 behavior contract

- At viewport widths at or below 1020 CSS pixels, Menu expands an in-flow grid
  of labeled destinations. Choosing a destination closes it and focuses the new
  screen heading. Escape closes it and returns focus to Menu. Above 1020px the
  existing persistent sidebar remains. No icon-only intermediate navigation.
- The compact header always exposes actual drive and catalog health. Storage
  details are a native disclosure with known capacity or an explicit unavailable
  state. These describe the connected Mac/SSD, not phone-local storage, internet
  connectivity or disconnected-phone readiness.
- At Chat content widths at or below 980px, New chat and Saved conversations
  precede the room; history starts collapsed. The toggle exposes its expanded
  state and controls relationship. Escape closes history and restores toggle
  focus. Opening a saved conversation closes history and focuses the composer
  after loading; failures remain visible. New chat closes history too.
- Compact Chat has no fixed minimum room/thread height. The message region is
  bounded by the visual viewport height, with a dynamic-viewport fallback. The
  composer stays in normal flow with safe-area spacing, avoiding overlap with
  messages; viewport resizing keeps a focused composer in view. Text entry is
  at least 1rem; enlarged text can wrap the send button onto its own row.
- Resizing must retain the draft and conversation. Model readiness, generation,
  persistence, deletion, CSRF and host-only API behavior are unchanged.

## Acceptance matrix

Check 320×740, 390×844, 768×1024, 820×1180, 1024×768, 1180×820,
1440×1000 and 844×390 CSS pixels, at 100% and 200% application text size.
Require no page-level horizontal overflow on Home/Chat, working menu/escape,
visible status, expandable storage, history open/select/close and focus return.
Also check a focused draft at 390×360 as a short-viewport keyboard proxy and
an unavailable-drive fixture. Screenshots and structured results must accompany
claims. Application text scaling is not actual browser zoom.

Use the synthetic `screen-review` entry and
`scripts/validate_responsive_layout.mjs`. It blocks external requests and never
calls real services or opens source content. Build into temporary storage and
serve on loopback. Set `PLAYWRIGHT_MODULE`, `CHROME_PATH`, `RESPONSIVE_ORIGIN`
and `RESPONSIVE_OUTPUT` as necessary; no dependency installation is required.

## P1 evidence and limits

Validation completed on 2026-11-18 using headless installed Chrome and synthetic
fixtures. [Structured report](evidence/responsive-p1/report.json): **16/16**
viewport/text combinations passed. All six tabs passed navigation and shared
status checks at 390px and 820px. History selection, Escape/focus return, storage
disclosure, unavailable-drive status and a 390×360 short-viewport draft/composer
check passed. No page errors or external requests were recorded.

Screenshots inspected: phone,
tablet,
320px / 200% text, and
short viewport.

The 200% Home check exposed an existing signature-search minimum-width overflow;
the button now fits its padded container and can wrap. The short-viewport check
also led to retaining normal-flow composer positioning instead of overlapping
messages with a sticky element.

Commands and results (from `frontend/` unless noted):

```sh
/opt/homebrew/bin/node node_modules/typescript/bin/tsc --noEmit
/opt/homebrew/bin/node node_modules/vite/bin/vite.js build --outDir /tmp/offline-kit-responsive-production
/opt/homebrew/bin/node node_modules/vite/bin/vite.js build --mode screen-review --base=./ --outDir /tmp/offline-kit-responsive-review
# From a temporary working directory:
python3 -m http.server 8778 --bind 127.0.0.1 --directory /tmp/offline-kit-responsive-review
# From repository root (use your installed Playwright module path):
PLAYWRIGHT_MODULE="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs" /opt/homebrew/bin/node scripts/validate_responsive_layout.mjs
git diff --check
```

TypeScript, production build, review build, browser script and diff checks passed.
The default x64 Node could not load the installed arm64 Rolldown binding; selecting
the existing arm64 Node v24.22.2 resolved the build without installing dependencies.
Vite reports large map/review bundle warnings and the existing review
`inlineDynamicImports` deprecation. No full Python backend suite was run for this
frontend-only slice. No PR was opened and no production bundle was replaced.
Build/test outputs used temporary storage; only selected synthetic evidence was
copied into this repository. No real service/data actions or downloads occurred.

Physical iPhone/iPad Safari and Chrome, software keyboards, browser chrome,
safe-area cutouts and VoiceOver remain manual acceptance gates. A short viewport
simulation does not establish software-keyboard compatibility. This work is
responsive desktop frontend behavior, not delivery of `apps/pwa/`, LAN access,
phone-local inference or mobile SSD/storage feasibility. MOB gates remain open.

## P2 behavior contract — 2026-11-18

RWD-04 and RWD-05 are implemented in the same desktop frontend. The compact
boundary is **760 CSS pixels of content width**, independent of device name.
At 768px viewport width the padded content uses the compact flow; at 820px it
can show a split view. Wider desktop windows retain side-by-side layouts when
content width permits, including through tablet viewport media-query ranges.

### Library and Search

- A compact item selection replaces browsing controls, results and the optional
  web-search panel with item details. Back to library/results remains available
  during loading and failure as well as after success. The screen title remains.
- Back preserves query, submitted query, category/readiness/source/ownership
  filters, loaded results, pagination, selected item and list scroll position.
  Focus returns to the precise triggering control without scrolling it away from
  the restored position. If that control no longer exists, focus goes to the title.
- Back aborts the pending detail read and invalidates pending action messages so
  late results cannot reopen the step. Retry stays within details and does not
  overwrite the return target. Existing preview/handoff/delete safeguards remain.
- On wide layouts results and details are both visible. The existing Close control
  clears selection and returns focus. Resizing an open detail retains its item;
  returning to compact mode restores the detail step.
- This is in-app Back navigation, not new URL routes or browser-history entries.

### Downloads

- Compact entry starts at Choose a pack, with the plan hidden. Preview plan opens
  Review plan, focuses its heading and hides the chooser. Neither step starts a
  transfer. An explicit catalog-to-download pack intent enters Review plan directly.
  A later normal navigation to Download starts at the chooser, without replaying
  a stale handoff intent.
- Back to packs keeps the selected pack and restores the triggering control and
  scroll position; direct-entry fallback focuses the selected pack's preview button.
- Wide layouts show chooser and plan together. Selection/review state survives
  resizing. Source, license, transfer cap, storage, warnings and the explicit
  transfer confirmation are retained. Transfer progress/cancel/error controls
  remain outside the step switch so an active transfer stays accessible.
- Empty registry, missing content and load errors retain the existing recovery
  states. No new persistence, API, network access or phone storage behavior.

### P2 validation

Completed on 2026-11-18 with headless installed Chrome. The
[P2 report](evidence/responsive-p2/report.json) records **14/14** viewport/text
combinations passing for Library, Search and Downloads. Detail failure/retry,
Back during a pending read, catalog-to-pack handoff, cross-breakpoint resizing,
canceled confirmation without transfer, and empty/unavailable registry states
also passed. No page errors or external requests were recorded. The
[P1 regression report](evidence/responsive-p2/p1-regression.json) records **16/16**
combinations plus cross-tab navigation and short-viewport Chat checks passing
against the P2 build.

TypeScript, production build, review build and `git diff --check` passed. The
existing Vite large-bundle and review `inlineDynamicImports` warnings remain.
Builds were emitted only to temporary storage; the served production bundle was
not replaced. No backend code changed and the Python backend suite was not run.
No dependencies were installed, no real file actions/downloads were performed,
and no PR was opened.

Inspected screenshots:

| Flow | Phone (390px) | Tablet split view (820px) |
|---|---|---|
| Library | Detail | List + detail |
| Search | Detail | Results + detail |
| Download | Review step | Choose + review |

Reproduction (build commands from `frontend/`; browser scripts from repository root):

```sh
/opt/homebrew/bin/node node_modules/typescript/bin/tsc --noEmit
/opt/homebrew/bin/node node_modules/vite/bin/vite.js build --outDir /tmp/offline-kit-responsive-p2-production
/opt/homebrew/bin/node node_modules/vite/bin/vite.js build --mode screen-review --base=./ --outDir /tmp/offline-kit-responsive-p2-review
python3 -m http.server 8778 --bind 127.0.0.1 --directory /tmp/offline-kit-responsive-p2-review
# Use the installed Playwright module; no installation/download is required.
PLAYWRIGHT_MODULE="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs" /opt/homebrew/bin/node scripts/validate_responsive_p2.mjs
PLAYWRIGHT_MODULE="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs" RESPONSIVE_OUTPUT=/tmp/offline-kit-responsive-p2-p1-regression /opt/homebrew/bin/node scripts/validate_responsive_layout.mjs
git diff --check
```

Use `scripts/validate_responsive_p2.mjs` against the
synthetic `screen-review` build. The fixture includes three metadata-only packs
with `example.invalid` sources; all transfer mutations remain disabled. Required
checks: 320/390/768/820/1024/1440px widths and 844px landscape, 100%/200% text,
list/detail visibility, filter/selection retention, Back focus/scroll restoration,
detail retry and cancellation, pack handoff, resize retention, and no transfer
requests from preview/back. Physical-device/assistive-technology limits above apply.

## Responsive / MAP-05 integration — 2026-11-21

See [the integration record](MAP05_RESPONSIVE_INTEGRATION.md) for preserved UI behavior, conflict decisions,
keyboard and breakpoint evidence, and outstanding device acceptance.
