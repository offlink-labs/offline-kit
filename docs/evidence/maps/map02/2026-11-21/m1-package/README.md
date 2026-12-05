# M1 acceptance package preparation

Prepared 2026-11-21. **Not an M1 acceptance result.**

Private bundle: `/Volumes/OFFLINE-KIT/map02-m1-acceptance-2026-11-21`.
The approximately 411 MB directory contains the built UI, application code,
configuration, three hash-verified original candidates plus disposable installed
copies, verified overview assets, Node 22.23.5, local Playwright modules, PMTiles
CLI, acceptance scripts and draft notice material. Python and Google Chrome
must already be installed on the target M1. The bundle is excluded from Git by
being outside this checkout; only tools, docs and preparation evidence are
committed. Do not publish the bundle or its traces.

- Prepared files have a SHA-256 manifest; `bundle-reference.json` records the
  manifest's digest and location. The original candidate hashes match the
  release plan; global assets passed `prepare_map_overview.verify`.
- Standalone `run_map02_m1_acceptance.py --preflight` passed before and after
  the development smoke run and final notice/tool updates.
- The bundled server and Node/Playwright successfully ran all three candidates
  with external origins denied. Three warm zooms per region were recorded
  (~514–517 ms on this development host). Raw `development-smoke.json` preserves
  the run, including one cancelled status fetch and unrelated missing-catalog
  503s. It is not target-M1 or OS-disconnected evidence.
- 36 tests passed: package/release tests plus M1 runner checks for missing network
  evidence, active connections, unavailable resource readings, manifest tampering
  and path traversal. Python compilation checks passed for all three new scripts.
- The target-only resource wrapper was not run as M1 acceptance here. It requires
  M1/8 GB hardware, a disconnected network snapshot and operator confirmation;
  automated success still leaves final acceptance false pending manual review.
- The test server/browser were stopped; no network settings were changed and no
  package data or notices were published.

Instructions: `docs/maps/MAP_02_M1_ACCEPTANCE.md` (also bundle `README.md`).
Review-only notice packet: `docs/maps/map02-release-notices/README.md`.
The packet includes locally preserved license texts with hashes and freshly
exported archive metadata; exact data-component provenance and counsel's final
notice/access requirements remain unresolved.

## Launcher follow-up

The bundle now includes executable `MAP-02 Acceptance.command`, with a menu for
preflight, confirmed offline acceptance, and the manual loopback viewer. It
selects an existing Python environment with the required imports and never
installs software or changes connectivity. The preparation script includes the
launcher in future bundles. Shell syntax checking and the actual bundled
launcher `--preflight` passed on the development host. This is still not an M1
acceptance run. The checksum manifest and bundle reference were refreshed for
the launcher and instructions; archive hashes were not changed.
