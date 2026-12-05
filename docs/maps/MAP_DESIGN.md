# Visual design and interactions

**Status:** Accepted design direction; screens remain unimplemented.

## Principles

Keep the restrained Protomaps cartographic aesthetic: soft cream/neutral land, muted water/parks, fine road strokes, uncluttered typography, deliberate visual hierarchy. Embed in OFFLINE-KIT's parchment UI. Respect existing Poppins headings and Lexend body where available, without assuming the map's label font license or glyph set.

## Primary screen

Full-area map, minimal search input, light floating zoom/compass controls, optional layers button, compact downloadable-region status indicator. Location detail opens as a side panel on desktop and bottom sheet on phone. Global map and downloaded regions should look like one map, with no unexpected theme switch.

## Key interactions

- Pan/zoom; show zoom limit and region-availability prompt instead of an empty grey canvas.
- Location search returns only installed-index matches; disclose geographic scope.
- Tap a region boundary or Download control to preview estimated bytes, source/date/license, scope, optional POI/routing packs and confirmation.
- Installed region detail exposes update, remove, coverage and last verified date.
- Toggle Standard (P0), Dark and Terrain (later); don't promise terrain without DEM data.
- Attribution is always visible and accessible. Full keyboard and touch support, accessible controls, responsive screen widths.

## Screen concepts to produce in implementation

1. Global explorer and global-search results.
2. Region download selection/preview.
3. Download manager and storage budget.
4. Detailed street-level viewer with POIs.
5. Offline search unavailable / incomplete data states.
6. iPhone map + region sheet and storage management.
7. Routing and terrain as later concepts.

## Visual QA

Check contrast, label legibility, 320px mobile widths, keyboard focus, voiceover/ARIA, reduced motion, 200% zoom, 8GB-Mac rendering, actual offline fallback tiles and translated place names. Avoid proprietary Google Maps appearance/assets.
