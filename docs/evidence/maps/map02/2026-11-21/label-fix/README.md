# Regional label ownership and expanded local seam checks

2026-11-21: **cross-source place-label duplication corrected; expanded local
isolation and regression checks passed.** MAP-02 remains unreleased and is not
accepted on target hardware.

## Change

The viewer now composes global and regional layers through `mapLayers.ts`:

- Regional symbols are restricted to geometry within the declared rectangle;
  global symbols use the complementary filter. Point labels therefore have
  exactly one source owner. Original Protomaps filters are preserved.
- All global/regional geometry is drawn before the label layers, avoiding
  labels being partially covered by regional landcover or earth fills.
- Regional backgrounds remain excluded, preserving the prior gray-seam fix.
- The existing installed/locked MapLibre style-spec 26.8.0 dependency is now
  declared directly for its legacy-to-expression filter converter. No new
  library version or downloaded software was introduced. An offline npm
  metadata lookup failed; the existing lock entry was retained and the root
  dependency declarations were updated without network access.

MapLibre evaluates `within` against tile geometry. Quantized boundary points
are owned by whichever side that predicate selects, always complementarily.
A whole line crossing the boundary is conservatively assigned to the global
source. Different simplifications/splits of line features can still differ
between source snapshots: these tests do not claim to prove every possible
road-label placement across all tiles. The specific observed locality-label
duplication is resolved. Multilingual labels remain multiline by design.

## Local validation

- Production frontend build (`npm run build`): TypeScript and Vite passed;
  map chunk remains approximately 1.14 MB with the existing size warning.
- `node --experimental-strip-types --test frontend/tests/map-layers.test.mjs`:
  three tests passed. They evaluate actual MapLibre filters for inside,
  outside, quantized boundary and crossing-line ownership; preserve original
  kind filters; compile every generated filter; and check background/layer order.
- `python3 -m unittest tests.test_map02_release tests.test_map_packages -q`:
  32 tests passed.
- Extended `validate_map02_isolation.mjs` with `MAP02_FIXED_VIEWS=1`: passed.
  The runner accesses the existing React map ref only inside the test browser
  to call `jumpTo`/`queryRenderedFeatures`; no production debug hook is shipped.
- 15 directional/zoom-out probes plus **81 fixed coordinate views** settled and
  were captured: four edge midpoints and four corners per rectangle at zooms
  5, 8 and maximum (Atlanta/Valencia 12, Portugal 11), plus Lisbon, Ponta Delgada
  in the Azores, and Funchal in Madeira at zooms 5/8/11.
- Every fixed view has zero detected cross-source duplicate place-label
  anchors. Detection groups rendered point labels by name and coordinates
  rounded to two decimals, then checks for multiple sources. This is a narrow
  duplicate check, not general OCR or a proof of zero text collisions everywhere.
- Browser denial control passed; zero external application requests, zero map
  HTTP errors and zero unexpected map failures. One local status request was
  cancelled during viewer recreation. Two unrelated missing-catalog 503 logs
  remain recorded. Regional 206 responses: Atlanta 52, Valencia 50, Portugal 156.
- All 96 directional/fixed captures passed the focused gray-background pixel
  check; the prior Valencia failure is rejected as its negative control.
- Archive hash/size/header/structural checks passed for all three candidates;
  production catalog and release gates were unchanged.

Visual review covered Atlanta fitted/west/east, Valencia fitted/north/southwest,
and Lisbon/Azores/Madeira at maximum candidate zoom. Selected screenshots are
committed. Every capture has a SHA-256 and local path in `artifacts.json`, as
does the local-only trace ZIP (it embeds map response data). The initial run
was interrupted after Atlanta and the first Valencia capture to add bounded
30-second idle waits and progress logging; only the subsequent full run in
`/private/tmp/map02-label-fix-2026-11-21-final` supplies the passing evidence.

## Remaining limits

At high zoom, the rectangular tile footprint still has an abrupt transition
from regional landcover/roads to the coarse zoom-5 global map. For example,
`valencia-area-candidate-fixed-north-z12.png` shows the real detail cutoff;
it is not a missing gray background. These extracts do not contain equal
resolution data outside their bounds, and no smoothing or invented detail is
claimed. Geometry extends to extracted tile edges, while label ownership uses
the declared coverage rectangle. Coverage disclosure and product acceptance
of these detail transitions remain necessary; `seam_review` stays false.

This is a bounded development-Chrome review, not an inspection of every tile,
every island, every language, or every possible label collision. The host
stayed online; browser-origin interception does not isolate host background
traffic. Physically disconnected target-M1 performance/resource acceptance and
counsel clearance remain open. No candidates were published.

## Repeat commands

Use the disposable server and environment variables in
[the isolation procedure](../isolation/README.md), adding
`MAP02_FIXED_VIEWS=1` and a new `MAP02_OUTPUT` directory. Then run:

```bash
python3 scripts/validate_map02_seams.py /private/tmp/map02-label-fix-2026-11-21-final \
  --fixed --known-bad docs/evidence/maps/map02/2026-11-21/isolation/valencia-area-candidate.png
```

The runner/browser and disposable server were stopped after testing.
