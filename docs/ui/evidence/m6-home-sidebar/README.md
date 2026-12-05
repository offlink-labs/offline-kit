# M6 shared sidebar and Home — implementation evidence

Date: 2026-11-12. Status: D1/D2 implemented and fixture-checked; sidebar/Home visual design approved by the user in chat on 2026-11-12; target-M1 checks pending. Search/Library follow-up implementation is documented in [D3/D4 evidence](../m6-search-library/README.md).

## Delivered behavior

- Shared desktop sidebar: Home, Chat, Search, Library, Download, Settings; selected state, local readiness, skip link, and focus transfer to the selected view heading. A labeled Menu replaces the sidebar on narrow windows; Escape closes it and restores focus.
- Home is the starting view. Local search opens Search; seven activity shortcuts open Chat or filtered Library views. Search initially reused the working catalog interface; the subsequent D3/D4 slice adds the full Search/Library layouts. Listen, Watch, and Play now open Music, Movies, and Games filters with explicit support guidance, not a player or launcher. Write code opens personal projects, with reference repositories available in the existing type filter.
- Recently viewed items and Ready offline cards are populated from the local API. Cards open item details; they do not automatically launch apps. Missing history, unavailable catalog/memory, loading, and retry states are explicit.
- Readiness requires a confined, present regular file and an available bounded text preview or supported installed app. Ready offline selects up to six items from the 60 most recently indexed canonical records. Recent history examines up to 24 retained entries and shows up to three still-valid items. These are shelves, not an exhaustive inventory.
- Item selections are saved only when auto-save is enabled. The existing retention and Delete memory controls govern the shelf. A path hash prevents a recycled catalog ID from resuming a different file. Retention changes now immediately clean expired recent activity as well as conversation memory. Source files remain untouched.
- Health refreshes when navigating and every 30 seconds; storage comes from the mounted filesystem. No connectivity claim is inferred from the browser's online flag.

## Comparison to the target

Reference: Home wireframe.

- Desktop implementation: 1536 × 1024 viewport, full-page capture. Matches the 200 px sidebar, navigation order, warm surfaces, olive selection/actions, local search, seven shortcuts, horizontal content shelves, and compact readiness summary. Uses the specified bundled fonts and written design tokens rather than generated raster font variations.
- Narrow implementation: 390 × 844 viewport, full-page capture. Sidebar becomes a labeled menu; search stacks; shortcuts wrap; shelves scroll horizontally and remain reachable by keyboard and touch.
- High-contrast rendering: Chromium forced-colors and reduced-motion emulation at 390 px.
- Intentional differences: fixture titles/order and filesystem/model values come from the synthetic API data; the interface does not include a sample-data caption in production. Ready offline displays individual usable files instead of invented collection counts. The sidebar says “On this Mac and SSD” instead of claiming the machine is disconnected. Home copy does not promise that every map/media/game integration is ready.
- Full-page captures may extend below the viewport. The original wireframes are acceptance references; the user subsequently approved the sidebar/Home design before authorizing the Search/Library slice.

All screenshot content is synthetic; storage values describe the disposable fixture's host filesystem, not the user's SSD inventory. No real conversations, downloaded content, or personal files are included.

## Validation

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`: **141 passed**. Existing resource/deprecation warnings were emitted.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_web tests.test_ui_memory -q`: **21 passed**, including final recycled-ID and mount-loss checks.
- `npm run build` from `frontend/`: TypeScript and Vite production build passed; no new dependencies.
- `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`, and `git diff --check`: passed. Planning did not transfer content or install software.
- [Browser results](browser-checks.json): Chromium 151.0.7922.34. Navigation, search handoff, preview, filtered maps, recent-history refresh, auto-save off, keyboard focus, mobile menu/Escape, and failure/retry passed. No horizontal page overflow at 1536, 1024, 780, 640, 390, or 320 px. No JavaScript errors; every observed page request stayed on loopback. Local Storage, Session Storage, IndexedDB, and Cache Storage remained empty.
- Forced-colors/reduced-motion emulation and 2× CSS-zoom reflow passed. CSS zoom is a proxy, not actual browser 200% zoom. Native VoiceOver, actual browser zoom, disconnected target-M1 operation and failure scenarios, and user visual review remain required.

Reproduce on a development Mac with the already-installed web and Playwright/Chromium dependencies:

1. Build the frontend with `npm run build` in `frontend/`.
2. From the repository root, run `PYTHONDONTWRITEBYTECODE=1 python3 tests/ui/home_fixture.py`. It uses a temporary catalog and UI-memory store and binds only to `127.0.0.1:8018`.
3. In another terminal, run `python3 tests/ui/check_home_browser.py`. It updates only synthetic fixture settings/history and the screenshots/report in this folder.
4. Stop the fixture with Ctrl-C; its temporary content is removed.

## API changes

- `GET /api/home`: bounded ready/recent shelves plus memory settings/status; `no-store` responses. Unsafe or absent files are omitted; missing/unsafe catalog or mount fails closed.
- `POST /api/items/{id}/recent`: explicit item selection, guarded by same-origin and CSRF checks; records only a validated catalog reference when auto-save is on.
- `GET /api/search` with an empty query: bounded browsing of up to 20 canonical items, honoring kind/source filters. Existing text search remains available.
- `GET /api/health`: adds filesystem total/used bytes alongside free bytes. Existing keys remain compatible.

No new schema migration, software installation, external request, or real-library write was performed for this validation. The production frontend bundle was rebuilt locally; release packaging and the final M6 sign-off remain separate.

## Post-redesign regression — 2026-11-13

This fixture script passed again after all six tabs were implemented. Captures were refreshed against the current production build. See [six-tab design completion](../m6-design-completion/README.md) for current validation, comparison notes and remaining manual gates. The original sidebar/Home approval remains recorded; refreshed screenshots do not imply new user acceptance.
