# Integrated local app update — 2026-11-25

The local app at `http://127.0.0.1:8011/` was rebuilt and restarted from
`codex/integrated-app-update-20261125`. Existing content, indexes and models were
preserved. No changes were published to GitHub.

## Integrated sources

- Preserved the complete current working tree in commit `60175b7`, including
  unified Search, music, reading, repository browsing and local UI refinements.
- Merged archived upstream `origin/main` at `b01005d`, including Maps package and
  search support, responsive behavior and public alpha documentation.
- Compared the current repository main at `709ec2d` and its local branch at
  `64cbeaf`; retained already-present newer changes and incorporated the empty
  result table and Library footer improvements.
- Reviewed the other local branches and dirty worktrees. Historical experiments,
  stale implementations and evaluation-only settings were not used to overwrite
  newer app functionality.
- Reconciled Maps lifecycle directory identity with the existing macOS volume
  guard, preserved regional GeoPackage rendering alongside the new overview,
  and restored upstream bounded reads for unknown-length downloads.

GitHub access was verified as the approved account before fetching. Local
commits use a neutral agent identity.

## Build and verification

The verified offline build used the pinned Node and npm artifacts and the
restricted Picomatch build policy. TypeScript and Vite passed. Existing large
map bundle warnings remain. The build used an existing local dependency cache;
no new packages or models were downloaded.

- System Python full suite: 762 tests, 761 passed. One server subprocess test
  cannot import FastAPI with user-site packages disabled in that interpreter.
- App Python targeted regression suite: all 15 server acceptance and HTTP
  download tests passed, including the above subprocess test.
- App Python full-suite attempt: 601 tests, 19 import errors because its test
  client dependency `httpx2` is absent. Runtime dependencies were not changed.
- Unified Search browser fixture passed mixed rows, shared filters, sorting,
  table actions, actual playback, queue and narrow layout checks.
- Music browser fixture passed metadata search, album ordering, artists,
  favorites, playlists, history, narrow layouts and paused reload.
- All six navigation views passed in both a temporary fixture and the live app,
  with no browser exceptions and external requests blocked.
- All five existing regional GeoPackages rendered, zoomed and returned to the
  overview without browser errors or external requests. Each viewer now owns
  its map-file handler for its mounted lifetime.
- Live health, unified catalog and Maps status endpoints returned HTTP 200.
- The served index matches SHA-256
  `f037714e704b03145c33eeb482c27743eb5e06b7daf18fae770271f4c5fd2b27`.

The verified build and detailed logs are under
`/private/tmp/offlink-integrated-build-o_w3ue2a` and
`/private/tmp/offlink-integrated-*.log`. Source and previous bundles are backed up
at `/Volumes/OFFLINE-KIT/offlink-update-backup-20261125-083405`.

The backend was restarted with the existing isolated Python runtime and
loopback-only binding. Existing persistent browser sessions remain supported.
