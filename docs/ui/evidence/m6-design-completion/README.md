# M6 six-tab design completion — 2026-11-13

Reviewed implementation: `5118d54` on `codex/library-browse`, plus the Library top-alignment correction committed with the review record. The user approved the shared shell and all six tabs on 2026-11-13 after seeing the wireframe comparisons and corrected Library screenshot. Post-redesign target-M1 checks remain open. Screenshots contain disposable synthetic data, never personal prompts or library content.

## Visual comparison

Production React/Vite assets are served by the real FastAPI application on loopback. Chromium 151.0.7922.34 captures desktop views at 1536 × 1024, with full-page capture where real metadata extends below the viewport. Each tab also has 390 px and forced-colors captures.

| Wireframe | Implemented screen | Comparison and intentional differences |
| --- | --- | --- |
| Home | Desktop, narrow | Shared sidebar, large search, seven shortcuts, recent/ready shelves and storage summary remain. Real fixture counts and readiness replace the image's illustrative values. |
| Chat | Desktop, conversation, narrow | Model selector/readiness, history column, spacious welcome/message area, composer and memory link match the layout. Adds readable citations, named deletion, refresh and explicit unavailable states. Suggestions prepare a prompt; grounded answers require eligible local sources. |
| Search | Desktop, narrow | Search/filter row, result cards, provenance/actions and separate Google panel retained. Stronger results heading and more compact card spacing improve hierarchy. Source URLs and truthful support notes can wrap beyond the sample image. |
| Library | Desktop, narrow | Ten categories, three-column desktop covers and selected detail panel retained. Wider detail panel balances provenance against the grid. The item-count row sits above both columns so the cards and detail panel align at their top edges; the desktop screenshot includes this approved correction. Readiness badges distinguish staged installers, missing apps and limited support. Additional source/readiness filters and separate publisher/local verification fields preserve functional scope. |
| Download | Desktop, failed job, narrow | Registered pack list and selected plan show source, rights, edition, freshness, destination and storage. Full per-file metadata extends the plan vertically. Explicit confirmation, progress/cancel/retry and verification states extend the pictured pre-transfer state. Source reachability is checked during an explicitly confirmed transfer; browsing does not probe remote sources. |
| Settings | Desktop, narrow | Two-column user/memory and model/apps/storage cards, reset control and confirmation guidance match the target. Uses installed model names, actual volume storage and detected app state. App path editing saves a validated preference without installation or launch. |

The written design tokens take precedence over generated raster typography: 200 px sidebar, 36 px page headings, locally bundled Poppins/Lexend/JetBrains Mono, parchment surfaces, olive controls, thin borders and no decorative card shadows. Supported behavior takes precedence over illustrative sample readiness. No new media player, game launcher, map viewer, model download or app installer is implied.

## Implementation and regression coverage

- Chat preserves local citations and saved history; auto-save off keeps new exchanges session-only. Errors preserve the draft prompt. Conversation deletion names its scope and preserves referenced source files.
- Settings persists optional display name, installed default model and registered application paths under the guarded SSD UI state database. Model listing uses bounded fixed-loopback Ollama requests, without redirects. Configuration writes require same-origin CSRF and confirmation. Unknown apps, uninstalled models and unsafe app paths are rejected. Runtime overrides are UI preferences; CLI configuration is unchanged.
- Every retention change requires confirmation, including an increase. Reset clears UI/runtime preferences and retains saved history. Delete memory retains preferences and source content. Loading or failed refreshes clear stale readiness and disable dependent actions.
- Download browsing is read-only. A transfer requires a registered plan, recorded source/license, bounded size, available space and explicit confirmation. Browser offline status blocks transfer; an online indication is not proof that a publisher is reachable. Local hashes and publisher checksum comparisons are described separately.
- Search and Library preserve filters, safe preview, confirmed mocked Finder/app handoffs, explicit Google handoff, metadata-only support and missing-content navigation to the selected download plan.

Reproduction: build with `npm run build --prefix frontend`; start `PYTHONDONTWRITEBYTECODE=1 python3 tests/ui/all_tabs_fixture.py`; run `python3 tests/ui/check_all_tabs_browser.py` with installed Playwright/Chromium; stop the fixture afterward. The fixture uses a temporary root, two synthetic local models and injected jobs. Its reference transfer writes only synthetic content into that temporary root; its maps transfer intentionally fails. No real model, app, installer or remote publisher is invoked.

See [browser-checks.json](browser-checks.json) for observed checks and limitations. The independent Home and Search/Library regression scripts also pass against their existing disposable fixtures. All observed browser traffic remains on loopback; prompts/citations are absent from browser Local Storage, Session Storage, IndexedDB and Cache Storage. This is fixture evidence, not a physically disconnected hardware test.

## Validation results

- Full Python suite: 151 tests passed in 29.014 seconds; existing resource/deprecation warnings.
- TypeScript/Vite build: passed using installed dependencies with npm offline mode.
- All-tab, Home and Catalog Playwright scripts: passed against disposable fixtures.
- Shell syntax, read-only bootstrap/content plans, `make lint` and diff whitespace checks: passed.

Updated static bundle: **419,498 bytes**, SHA-256 `948f08413e27de5138c1709449a85ba9d3c9b3652a46a6b3f91d5b888bbe5916`. Packaged files exactly match `frontend/dist`; four bundled font files, three OFL notices and runtime notices were verified. The provisioning manifest records this local build.

## Remaining acceptance

User visual approval is recorded in [M6 acceptance](../../M6_ACCEPTANCE.md#ui-design-acceptance). Native VoiceOver, actual 200% browser zoom, macOS accessibility settings and disconnected operation/failure scenarios on the intended 8 GB M1 remain manual gates. CSS zoom and forced-colors/reduced-motion emulation are useful regression checks but do not replace those gates. The review record and Library alignment fix are committed together; no push or merge is included.
