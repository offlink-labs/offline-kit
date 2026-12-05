# Unified Search

Search displays one stream of files, scanned music and registered apps. Tracks
replace the generic file result for the same path and retain artist, album,
duration, playback, VLC (when available), queue and personal-library actions.
The persistent player remains available. Library browsing retains its existing
category views.

`GET /api/catalog?unified=true` applies one category/source/kind/readiness filter
set, ordering and offset across all result types. Registered apps participate in
pagination. Music can appear before its file is indexed. Search covers music
title/artist/album tags as well as indexed filenames and text. Relevance orders
exact titles, phrase-containing titles, token-containing titles, then other
matches, with stable title/type/id tie breakers. Title sorting is also available.
The existing catalog response remains the default for compatibility.

Each request examines at most 100 candidates, returning at most 48 results.
Readiness is checked after safe file inspection; a filtered batch may be empty
with more results available. Counts describe loaded items, not an estimated
total. Playing a result queues compatible music from the loaded results in their
current order, starting with that track. More music joins that selection after
loading additional results and pressing Play again.

## Validation — 2026-11-25

All fixtures use temporary storage and generated tones. No original media was
changed, no remote content was fetched, and no GitHub actions were performed.

- TypeScript: `scripts/ui-build-tools/node frontend/node_modules/typescript/bin/tsc --noEmit -p frontend/tsconfig.json` passed.
- Unified API: `PYTHONWARNINGS=ignore python3 -m unittest discover -s tests -p 'test_unified_search.py' -q` — 5 passed.
- Existing music API: same discovery with `test_music*.py` — 31 passed.
- Existing web API: same discovery with `test_web.py` — 31 passed.
- Vite build to `/private/tmp/offlink-unified-search-dist` passed; existing reader
  import-meta and large map-bundle warnings remain. This is an isolated review
  build, not a release build or deployment.
- `MUSIC_DIST=/private/tmp/offlink-unified-search-dist python3 tests/ui/check_unified_search_browser.py`
  passed: mixed rows, query, category filtering, sorting, table actions, actual
  audio progress, queue action, 390px layout and absence of browser exceptions.
  External browser requests were blocked.
- `git diff --check` passed.

The checkout's Python environment lacks `httpx2`; API tests used the available
system Python environment instead. Browser evidence is Chromium fixture evidence,
not a Safari or real-library acceptance claim. The initial review did not restart the app. The subsequent verified build and
live deployment are recorded in [the integrated update](INTEGRATED_APP_UPDATE_2026-11-25.md).

Screenshots: desktop,
mobile.
