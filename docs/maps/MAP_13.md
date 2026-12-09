# Regional discovery and installation



Open Download → Browse regional maps and search for Malta. Stop before
confirming a transfer when checking the production catalog. The test catalog
contains 50 synthetic options and is never bundled. To exercise it offline,
run the browser test in frontend/tests/check-map13-browser.py. It intercepts requests and simulates the UI lifecycle.
The separate Python route test uses real download, receipt, install and archive
handlers with a synthetic provider and temporary workspace.

- **13.1** Parent chains are cycle checked. A parent package is suggested when
  its polygon matches its declared parent area. Curated `overlap_ids` represent
  partial alternatives, including other providers. No bounding-box inference.
- **13.2** Run `python3 scripts/discover_map_packs.py index.json` with one or
  more local snapshots. Standard output contains a deterministic pending queue.
  Geofabrik-style FeatureCollections use properties.id, name and urls.pbf.
  A normalized index uses provider_id and entries with id, name, format,
  source_url and optional edition. Each input is capped at 2 MiB. Split larger
  snapshots first. Conflicting identities fail. All candidates remain disabled.
  No remote fetching, scheduling or catalog updates occur.
- **13.3** Downloads and Maps reuse the same local search, provider details,
  confirmation and viewer. Legacy library packs stay on their existing path.
- **13.4** Active transfers use artifact, edition and digest. Saved downloads
  use the local receipt inventory. Installation rechecks the file. A changed
  file blocks reuse. An existing installed edition must be managed separately.
- **13.5** Regression commands in frontend/tests/check-map13-browser.py ran in a temporary checkout with existing
  dependencies. No provider traffic or changes to production pack manifests.

- **13.6** Both surfaces use the same compatibility and recommendation data.
  Direct PMTiles v3 uses Protomaps. The bounded Shortbread ZIP profile needs
  a reviewed member and inner hashes. Raw PBF stays on the legacy data path.
  Registered local GeoPackages retain their existing installer in Your maps.
  Exclude partial matches and unavailable editions from recommendations.
  Prefer direct coverage, then the smallest retained footprint among equivalent
  options. Different coverage or capabilities require a user choice.
- **13.7** Cards show transfer, installed file, retained total, available
  space and the additional space needed. For a direct file of size D the
  import hard link adds no payload and the managed copy adds D. For an
  archive of size D with member size M, extraction and installation add 2M.
  The full peak is therefore 2D or D + 2M plus 20 MiB reserve. After download
  subtract D from the additional requirement. ZIP retries conservatively
  reserve the full extraction cost. Unknown capacity blocks new actions.
  Recheck before writes and after queueing. Keep original files and receipts.
  A different source with matching size and hash gets a warning. Never use
  another provider's receipt to authorize installation.
- **13.8** The Python lifecycle test restarts the service between stages and
  reads the installed archive through the range endpoint. The Chromium test
  reloads the production UI with intercepted routes and renders the same
  synthetic single-tile polygon in MapLibre. It checks regional source reads
  and the viewer's rendered-feature signal with outbound requests blocked.
