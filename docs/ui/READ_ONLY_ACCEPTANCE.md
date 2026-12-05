# Initial read-only UI slice acceptance

This records the PR #12 search-only baseline. The later bounded preview and
named app handoff slice is described in [PREVIEW_HANDOFF_ACCEPTANCE.md](PREVIEW_HANDOFF_ACCEPTANCE.md).

The tracked `frontend/` React + TypeScript application builds with Vite from
the committed npm lockfile. The tracked FastAPI application in
`src/offline_kit/web.py` serves the built assets and read-only catalog endpoints
on one origin. It uses the existing SQLite/FTS index; search and item details
return metadata and provenance without opening an arbitrary path or launching
an application. The API accepts only loopback Host headers and marks responses
`no-store`. Empty, loading, missing-index, and unsupported-format states are
visible in the UI. Runtime requests target only same-origin `/api/` routes.

Run from the checkout root:

```sh
make index
make ui-build
make ui-serve
```

Then open `http://127.0.0.1:8000/`. If port 8000 is occupied, use
`make ui-serve UI_PORT=8011` and open the matching loopback URL. `ui-build`
uses `npm ci --offline` and requires the exact lockfile packages to have been
staged in the npm cache.
The built `frontend/dist/` bundle is local and generated; it is ignored by Git.
For a release or replacement Mac, stage and verify the bundle and the matching
Node/npm build artifacts. The checkout alone does not yet constitute an offline
rebuild kit. The current stylesheet uses system fonts while local licensed font
assets are pending the full M6 shell acceptance gate.

Acceptance evidence on the development Mac:

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -q`: 96 tests passed, including five temporary-root web API checks.
- `make ui-build`: `npm ci --offline` installed 23 cached packages; TypeScript and Vite production build passed. The local host used Node 25.2.1; `.node-version` pins intended Node 22.12.0 but that exact runtime was not tested here.
- The production bundle contains local `/assets/` script and style references. The API tests verify same-origin asset serving and no write endpoint.
- An additional local TestClient check served the compiled bundle (`/` returned 200 and both local assets returned 200). The UI CI workflow installs pinned direct Python dependencies and builds from the npm lockfile. Both the UI and offline checks passed on PR #12 (UI run, offline run).
- A local browser loaded the production bundle on loopback, searched for `offline`, returned three catalog results, and displayed the selected item's path, format status, and source metadata. This was a connected development host, not a fully disconnected hardware acceptance run.
- This was the first read-only M6 slice. At that point, file previews, named app handoffs, downloads, chat, UI memory controls, bundled licensed fonts, and a complete offline browser/hardware check remained M6 work.

The available development host is a 24 GB Apple M5, not the target 8 GB M1.
A temporary Ollama instance using existing SSD models on `127.0.0.1:11435`
returned `READY` from `gemma3:1b` in 2.10 seconds and was stopped. The normal
`make offline-test` could not claim port 11434 because a separate Ollama process
already owned it. Neither run measures the target M1's peak memory. The API and
UI tests use synthetic catalog content and make no live source claims.
