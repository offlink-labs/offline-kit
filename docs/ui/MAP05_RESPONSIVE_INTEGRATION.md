# MAP-05 and responsive integration — 2026-11-21

Integrated clean MAP-05 branch head `76bbc0058b8684e974c5045be69a568768203a80`
(including the preceding Lisbon v4 changes at `8dc783b`) into the working tree
at `/Volumes/OFFLINE-KIT/offline-kit-main`, branch `codex/responsive-p1`, based on
`24c0382`. This is a file-level integration preserving existing unrelated work;
it does not create a merge commit. The MAP-05 checkout was read-only.

## Preserved behavior and overlap decisions

- Retained regional result type inside the button label, optional country
  separator, region display name, and no-result edition from the search response.
  The v4 recovery test verifies the v2 fallback message too.
- Retained reviewed newer-edition notices (including v3 → v4), settlement/landmark
  ranking, v4 aliases, and the latest London/Sydney/Valencia bare-name defaults and reviewed Oriente station preference.
- Kept the update/rollback focus guard and added visibility checking: completion
  cannot target Maps search while compact catalog details hide its parent panel.
- Preserved local renderer readiness and rejected-PMTiles-cache recovery changes,
  selected-result invalidation after index lifecycle changes, synthetic fixture
  support and removal semantics.
- Added ResizeObserver cleanup/re-measurement for Maps. The dedicated integration
  test caught a stale canvas width after catalog hide/show; all 18 boundary/text
  cases now pass with container and canvas dimensions matching.
- Combined the Atlanta fixture and Lisbon manifests. The two existing schema-v3
  layouts remain separately queried: bundled synthetic indexes retain aliases and
  locality; Lisbon v4 uses one FTS row per name with deduplication and ranking.
- Fixture regeneration now preserves other regions; a new temporary-directory
  regression test verifies repeat builds retain Lisbon base/update entries.
- Preserved local fixture-specific evaluation/renderer tools under
  `collect_map05_browser_fixture.mjs`, `collect_map05_m1_fixture.py` and
  `evaluate_map05_fixture.py`. The original names now use the incoming Lisbon
  evaluators. Atlanta candidate evidence remains at its original path; incoming
  Lisbon candidate evidence is preserved as `accuracy-lisbon-candidate.json`.
- Existing MAP-04, dependency-review, licensing/counsel, release-rollback and
  mobile-app work was not replaced. Overlapping files were backed up before
  integration; [input hashes](evidence/map05-integration-2026-11-21/integration-inputs.json)
  identify the original files and pinned incoming revisions.

## Validation

All browser lifecycle mutations operate on disposable copies of map/index
packages. External browser origins and service workers are blocked. No package
installation, update or removal was performed against the real SSD content.
During integration validation, production and review bundles were built into `/tmp`. No dependencies were installed or downloaded.

- TypeScript and both Vite builds passed. Existing bundle-size and review-build
  deprecation warnings remain.
- [Python tests](evidence/map05-integration-2026-11-21/python-tests.txt): 77 Maps
  tests, 2 index-builder tests, 5 M1-collector tests — **84 passed**.
- [Lisbon v4 accuracy](evidence/map05-integration-2026-11-21/accuracy-v4.json):
  **49/49 passed**, including latest city-ranking and Oriente expectations.
- [v4 keyboard](evidence/map05-integration-2026-11-21/keyboard-v4.json): update
  v2 → v3 → v4 and rollback, keyboard search, Seixal accessible-label
  disambiguation, Oriente selection across restart, and exact edition no-result text passed.
- [v4 recovery](evidence/map05-integration-2026-11-21/recovery-v4.json): missing
  and corrupt active-v4 fallback, response-edition labeling and restoration passed.
- [Focus/breakpoints](evidence/map05-integration-2026-11-21/focus-breakpoints.json):
  delayed update while Maps is hidden, Catalog Back focus, and **18/18** cases
  at 100%/200% text passed. Cases cover 390, 768, 791, 792, 793, 820, 1020,
  1021 and 1180px, including exact 759/760/761px content widths at 100% text.
- [v3 keyboard](evidence/map05-integration-2026-11-21/keyboard-v3.json): passed.
- [P1 responsive](evidence/map05-integration-2026-11-21/responsive-p1.json): **16/16 passed**.
- [P2 responsive](evidence/map05-integration-2026-11-21/responsive-p2.json): **14/14 passed**.
- After the final ranking delta, [77 Maps tests](evidence/map05-integration-2026-11-21/python-maps-final.txt), v4 keyboard, accuracy and all 18 focus/breakpoint cases passed again; frontend assets were unchanged by that delta.

The ordinary runtime lacked the HTTP test-client dependencies; an old acceptance
venv lacked FastAPI/Uvicorn. Those initial environment failures are not application
failures. The existing qualification environment supplied the Python tests; the
working SSD runtime supplied browser-test servers. No environment was modified.

### Reproduction

From repository root, set the installed Playwright module and Chrome executable,
`MAP05_PYTHON` to a working server Python, and `MAP05_STATIC_DIR` to the temporary
production build. The tests accept existing package files as read-only inputs:

```sh
node scripts/check_map05_keyboard_v3.mjs DATA_ROOT V3_SQLITE NEW_REPORT
node scripts/check_map05_keyboard_v3.mjs DATA_ROOT V4_SQLITE NEW_REPORT m4-2026-11-11-v4
node scripts/check_map05_v4_recovery.mjs DATA_ROOT V4_SQLITE NEW_REPORT
node scripts/check_map05_responsive_focus.mjs DATA_ROOT V4_SQLITE NEW_REPORT
python -B -m unittest discover -s tests -p 'test_map*.py'
python -B -m unittest discover -s tests -p 'test_build_places_index.py'
python -B -m unittest discover -s tests -p 'test_collect_map05_m1.py'
```

Build from `frontend/` using the installed arm64 Node and Vite, with explicit
`--outDir /tmp/...`; use `--mode screen-review --base=./` for the synthetic build.
Serve that build on loopback and run `validate_responsive_layout.mjs` and
`validate_responsive_p2.mjs` with `RESPONSIVE_ORIGIN` and separate output paths.

These are development/browser-fixture results, not physical iPhone/iPad,
VoiceOver, offline hardware isolation or 8 GB M1 acceptance. Those gates remain
open. The follow-up delivery commits this integration and rebuilds the local served app
and authenticated synthetic device preview. No push or PR is included. The
preview exercises layouts with fixtures; it does not expose the SSD backend.
