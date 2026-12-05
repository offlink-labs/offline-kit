# Regional background correction and isolated rerun

2026-11-21: **known gray-background defect fixed; browser isolation passed.**
Full MAP-02 acceptance is still open.

`Maps.tsx` now excludes the full-canvas `background` layer from the regional
style overlay. Global background and geometry remain visible where a regional
extract has no tiles. Regional data layers retain their existing order and
styling. No archive, production catalog or release gate was changed.

The frontend was rebuilt with TypeScript checking and Vite. The existing
1.14 MB map-chunk warning remains. `build-and-trace.json` identifies the tested
index and the local Playwright trace (not committed because it embeds archive
response data). Chrome 157.0.8103.79 used a fresh headless context and the same
disposable loopback catalog as the preceding isolation run.

## Checks and outcomes

- `npm run build` in `frontend/`: passed.
- `python3 -m unittest tests.test_map02_release tests.test_map_packages -q`:
  32 tests passed.
- `scripts/validate_map02_isolation.mjs`, with the environment variables from
  [the previous run](../isolation/README.md): passed. Output directory was
  `/private/tmp/map02-seam-fix-2026-11-21`.
- External denial control passed. Zero external application requests, zero map
  HTTP errors, one explicitly recorded cancelled local status fetch, and no
  unexpected map failures. Successful regional 206 responses: Atlanta 20,
  Valencia 15, Portugal 16. Overview restoration passed.
- The runner now captures west/east/north/south keyboard-pan probes and a
  zoom-out probe for each region, refitting between probes. All 15 settled
  views rendered. Actual zooms are in `report.json`; responsive layout and
  scrolling affect fit zoom, so these are not fixed-coordinate comparisons.
- `python3 scripts/validate_map02_seams.py
  /private/tmp/map02-seam-fix-2026-11-21 --known-bad
  docs/evidence/maps/map02/2026-11-21/isolation/valencia-area-candidate.png`:
  passed. This uses the already installed Pillow package. The check requires
  all 15 captures, rejects the prior known-bad image, and requires gray
  `#cccccc` pixels below 1% per view. The original failure was 28.338%; every
  new probe was below 0.015%. See `pixel-check.json`.

Visual inspection of Atlanta detail/east, Valencia detail/north and Portugal
zoom-out confirms global context is visible instead of blank gray. The Atlanta
east image still shows the expected abrupt drop in detail when transitioning
to the lower-resolution global archive. Label overlap remains observable in
some views; the change does not establish deterministic label precedence or
correct all style/label behavior. The pixel test detects this specific blank
background regression, not arbitrary visual defects.

The host stayed online. Browser interception does not isolate Chrome background
traffic or other host processes. Target-M1 OS-disconnected/resource acceptance,
label review, exact edge/corner coordinates at maximum zoom, and comprehensive
Portugal-island tile joins remain pending. The release `seam_review` and
`network_isolation_and_browser_trace` gates remain false. The temporary server
and test browser were stopped after the run. No candidates were published.
