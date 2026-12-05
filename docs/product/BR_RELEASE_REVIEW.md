# OFFLINK UI migration — application review

Status: review-ready on 2026-11-16. This branch contains BR-00 documentation, approved BR-01 shared tokens/components, BR-02 migration of shell and all desktop screen bodies, and a test-only CI dependency repair. BR-03 identity master artwork remains open and is not represented as final.

## Scope and provenance

- Brand primitive source: `offlink-brand` commit `e6f2ff3dc8c19f83cd324f5fd768c868919efb8c` (brand PR #1 (private brand archive)); local snapshot and SHA-256 in `packages/ui/brand/manifest.json`.
- Executable UI lives in `packages/ui` and `frontend`. Production builds contain no review fixture transport; no runtime fetch of the private brand repo.
- Shared semantic states preserve readiness, provenance, offline, download, privacy, warning and destructive behavior. Map tiles and package data are unchanged.
- Original checkout has unrelated Maps/translation edits. This clean branch applies only the two brand commits onto GitHub `main` at `dc6162b`; the 16 unpublished M8 commits are outside this PR.

## Validation

Disposable Python 3.12 environment from `requirements-ci.txt` with pinned `httpx2==2.16.0`: full unittest suite passed (466 tests on the isolated direct-to-main checkout; 467 after the follow-up test below). `scripts/run_ci_tests.py --check-only` passed. `scripts/check_release.py --root .` passed with 262 dependency records. `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`, `scripts/generate_scoped_themes.py --check` and `scripts/check_brand_snapshot.py` passed. TypeScript and Vite production/screen review builds passed using locked packages in a disposable checkout. Browser review passed 24 Home/Library theme/width/text-size configurations, 200% narrow reflow on Search/Chat/Download/Settings, forced colors/reduced motion, native navigation/selection/preview/failure recovery, and offline request isolation with zero page errors or external requests. See [screen evidence](evidence/br02/continuation/checks.json).

The standalone [BR-02 review](/Volumes/OFFLINE-KIT/planning/brand-transition/br02/review.html) contains synthetic data. It does not establish full WCAG conformance or identity artwork clearance.

### 2026-11-16 acceptance follow-up

On base commit `8453b56`, the real FastAPI import and delete routes were exercised through `TestClient` with a disposable temporary content root and a small synthetic `.zim` payload. The reproducible check is `test_web.WebTests.test_user_zim_copy_and_confirmed_delete_on_disposable_root` in `tests/test_web.py`. Import returned 200 and the copied bytes and reported SHA-256 matched; a duplicate returned 409 without overwriting; a traversal filename returned 400. Deletion without same-origin session authorization returned 403, deletion without explicit confirmation returned 400, and authorized confirmed deletion returned 200. An unrelated fixture file was preserved. No network request, application install, production drive write or data download occurred. The temporary root was removed after the test. This is API evidence, not a real Kiwix archive validation or a complete browser import/reindex/delete flow.

Exact follow-up checks from this branch: `/tmp/br-review-py/bin/python -W ignore::DeprecationWarning -m unittest discover -s tests -p test_web.py -v` passed 22 tests; `/tmp/br-review-py/bin/python -W ignore::DeprecationWarning -m unittest discover -s tests -v` passed 467 tests in 27.272 seconds; `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`, and `git diff --check` passed. The Make targets only printed plans; they did not transfer or install content. The test Python is on a disposable environment, while all file-action fixtures use temporary roots.

The connected `/Volumes/OFFLINE-KIT` has no `maps/` or `maps/packages/` directory, and a read-only scan found no `.pmtiles`, `.mbtiles` or `.gpkg` files there. Live map rendering with a verified installed package therefore remains untested. Native VoiceOver interaction and the target 8 GB M1 runbook in [MAP-01](../maps/MAP_01.md#m1-acceptance-runbook) also remain unobserved. Existing browser keyboard, reflow and forced-color evidence remains fixture-based. These checks are open release gates; this follow-up does not change MAP-01 acceptance or authorize a merge.

### Browser file-flow follow-up

The production UI build was served on `127.0.0.1` with a disposable temporary content root and the repository's real SQLite indexer. Headless Chrome completed Library → choose `.zim` fixture → upload → index → item detail → confirm Delete from SSD → reindex. The new item appeared in the UI and catalog after import; it disappeared from both after deletion. The browser accepted one destructive confirmation, made zero external requests, and reported zero page errors. The [request/response record](evidence/br02/continuation/file-flow.json) and imported / deleted screenshots capture the result. The disposable root was removed after the server stopped. The 49-byte fixture is not a valid Kiwix archive; archive parsing and reading remain untested. This check ran on the M5 development host, not the target M1.

## Next gate

Review the application PR and interactive screens. Record native VoiceOver/keyboard results, verified installed-map rendering and target-device measurements, and reading of a valid user-owned Kiwix archive if that behavior is in release scope. Merge only after required CI and these manual checks pass and their evidence is reviewed. This branch is not deployed.
