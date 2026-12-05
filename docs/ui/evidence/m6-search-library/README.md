# M6 Search and Library — implementation evidence

Date: 2026-11-12. D3/D4 implemented and fixture-validated; user visual acceptance and target-M1 rechecks pending. The user approved the shared sidebar/Home design before authorizing this slice. That approval does not sign off hardware or accessibility checks.

## Wireframe comparison

- Search desktop, against the Search target: prominent local search with Clear; type, readiness, and source filters; vertical result cards with readable excerpts, location, provenance, availability, and metadata-only labels; separate internet-required Google panel. Item details appear beneath that panel when selected. Search ranking comes from the catalog, so fixture order differs from the wireframe.
- Library desktop, against the Library target: all ten category chips, a three-column cover-placeholder grid, selected-card outline, and a separate item-detail panel with supported actions and provenance. Library also exposes readiness/source filters and repository ownership. The fixture contains more than six items, so the full-page capture extends beyond the desktop viewport.
- Search narrow and Library narrow: 390 px viewport; navigation collapses, filters wrap, result actions stack, and the detail panel follows the grid. Selecting details moves keyboard focus to its heading; Close returns focus to the selected card/title.
- Search high contrast: forced-colors and reduced-motion emulation.

Desktop captures use a 1536 × 1024 viewport and full-page capture. Data is entirely synthetic, with example.invalid source references and mocked app installations. These are implementation screenshots, not additional generated wireframes. Source verification and local integrity-check dates are shown separately; an index timestamp is not presented as source verification. Exact generated raster typography is replaced by the approved bundled fonts and written design tokens.

## Behavior and scope

- Search and Library share a typed catalog component and backend category/readiness data. Draft queries are submitted on Enter/Search; filters apply to the submitted query. Clear and Retry preserve predictable local behavior. Pagination retains filters, and an empty readiness-filtered batch offers continuation rather than falsely declaring the catalog empty.
- The category order is All, Docs, Repos, Maps, Apps, Kiwix, Read, Music, Movies, Games. Repos combines personal projects and reference repositories, with an ownership filter. Kiwix archives also appear in Read, retaining the same catalog ID. Documents and readable references share Docs/Read membership. Audio/video are classified by supported file extensions; game assets use explicit media/games paths or known game formats. Classification never implies player or launcher support.
- Configured Kiwix/VS Code registrations and host-tool/runtime artifacts from the provisioning manifest appear in Apps and relevant global searches. Installed-app detection and staged-installer presence are distinct. A staged file does not imply publisher verification, a runnable installer, or an installed application; recorded blockers are displayed. No installer runs from these views.
- Item actions preserve bounded text previews and named Kiwix/VS Code handoffs. Open preview stays local. App launches and Finder reveal require an explicit confirmation; revealing an installer does not execute it. Missing/unsafe files disable open/locate. Missing registered content offers a review-only handoff to the Download tab with pack/item context; transfer still needs the existing explicit download confirmation.
- Google receives the current input only after clicking “Search the web with Google”; it opens in a separate tab with no opener/referrer. No external artwork, source, or web request happens during local search.
- Selecting a numeric catalog item preserves the existing auto-save/retention-controlled recent-history behavior. App/installer registrations are inventory entries and are not persisted as recent catalog-file history. No sensitive state is placed in browser storage.
- Media playback, game launching, broader app detection/configuration, new map renderers, and the Chat/Settings/Download redesigns remain outside this slice.

## API and safety

- `GET /api/catalog`: additive API with query, category, kind, readiness, source, offset, and limit. Returns enriched file records, registered app/installer metadata, source options, warnings, and a continuation offset. Processes at most 100 candidate files per request (with one-row lookahead); default page size is 24 files and maximum 48. Registered entries are separately bounded by a 1 MB/256-artifact provisioning registry and returned only on the first page. Source options are capped at 1,000.
- `GET /api/items/{id}`: adds category, actual safe-file size, readiness, action availability, optional registered download pack, source verification, and local integrity metadata. Existing fields remain compatible. Existing `/api/search` and CLI behavior remain available.
- `GET /api/registered/{id}`: refreshes only server-known app/installer records. Paths originate from configured app mappings or the validated local provisioning registry, never arbitrary client paths.
- Confirmed `POST /api/items/{id}/locate` and `POST /api/registered/{id}/locate` use same-origin/CSRF enforcement. Files are resolved through no-follow SSD directory descriptors, checked for regular-file/device identity, and rechecked before Finder receives an argument list. Configured app directories are checked separately. Test injections record calls instead of invoking Finder/apps.
- Readiness checks do not execute or hash whole source files, install tools, access external services, or mutate catalog/source data. Unknown provenance remains “Not recorded.” No migration or new runtime dependency was added.

## Validation

- `npm run build --prefix frontend`: TypeScript and Vite production build passed.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`: **147 passed**. Existing resource/deprecation warnings remain.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_web -q`: **19 passed**, including overlapping categories, source/readiness filtering, bounded pagination, safe-file size and missing states, review-only download handoff, same-origin/confirmation checks, installer/app distinction, and symlink/registry rejection.
- `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`, and `git diff --check`: passed. Planning did not install software or transfer content.
- `python3 tests/ui/check_catalog_browser.py`: [browser report](browser-checks.json), Chromium 151.0.7922.34. Passed search, clear, pagination, all category/type/readiness/source controls, ownership filtering, previews, setup guidance, confirmed mocked Finder/app actions, focus/close return, failure/retry, and explicit Google URL construction. Google navigation was intercepted; no query was sent to Google during validation.
- `python3 tests/ui/check_home_browser.py`: existing Home/navigation/history regression passed with the new catalog views, including recent-item updates and auto-save-off behavior.
- No page-level horizontal overflow at 1536, 1280, 1024, 780, 640, 390, or 320 px in Search and Library. No JavaScript errors or external page requests. Local Storage, Session Storage, IndexedDB, and Cache Storage stayed empty. Forced-colors/reduced-motion and 2× CSS-zoom reflow checks passed.

Native VoiceOver, actual 200% browser zoom, real Finder/app handoffs, disconnected target-M1 behavior/failure scenarios, and user visual acceptance remain pending. CSS zoom and synthetic fixtures do not replace those checks. The browser tests use the production bundle; release archive/manifest packaging is still a separate release step.

To reproduce with existing development dependencies, build the frontend, run `PYTHONDONTWRITEBYTECODE=1 python3 tests/ui/catalog_fixture.py` from the repository root, then run `python3 tests/ui/check_catalog_browser.py`. The server binds only to `127.0.0.1:8019` and owns a temporary catalog, fake apps/installers, and UI memory. Stop with Ctrl-C to remove its state. The test updates only fixture state and evidence files. No real library, installer, or app is opened.

## Post-redesign regression — 2026-11-13

This fixture script passed again after all six tabs were implemented. Captures were refreshed against the current production build. See [six-tab design completion](../m6-design-completion/README.md) for current validation, comparison notes and remaining manual gates. The original sidebar/Home approval remains recorded; refreshed screenshots do not imply new user acceptance.
