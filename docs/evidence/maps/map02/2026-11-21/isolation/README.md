# MAP-02 browser-level isolation — 2026-11-21

**Browser-level isolation passed. Seam acceptance still fails. OS-disconnected
and target-M1 acceptance remain open.**

User explicitly authorized the standalone Playwright runner for this test.
The existing disposable server at `http://127.0.0.1:8778` served the same build
and candidate catalog described in [the seam review](../README.md). Chrome
157.0.8103.79 ran headless with a fresh context, blocked service workers and
request routing installed before navigation. Every HTTP(S) origin except this
exact loopback origin was denied; all WebSockets were denied. The host stayed
online. This does not isolate Chrome's own background traffic or other host
processes and must not be reported as a physically disconnected run.

The negative control navigated a separate tab to
`https://map02-network-control.invalid/`. Routing intercepted and aborted it
before network transfer. The application then loaded from loopback; its
request log contains **zero external application requests**, zero unexpected
map request failures and zero map HTTP error responses. Each candidate reached
ready/idle, keyboard panned, and was hidden to restore the global overview.

| Candidate | Observed ready time | Regional 206 responses | Pan settle time |
| --- | ---: | ---: | ---: |
| Atlanta | 315 ms | 5 | 331.5 ms |
| Valencia | 300 ms | 3 | 327 ms |
| Portugal | 315 ms | 5 | 329.3 ms |

These are single development-host observations ending at the app's ready/idle
signal, with shared assets already loaded. They are not cold-start,
visible-label timing or target-device performance acceptance. The screenshots
confirm rendered map content but also preserve the gray-background seam defect.

One `/api/maps/status` fetch was aborted with `net::ERR_ABORTED` during viewer
recreation. The component uses an AbortController in effect cleanup; the runner
records these specific cancelled status fetches separately, while failing on
other map failures or any map HTTP error. Two unrelated 503 console entries
come from the disposable root's missing library/catalog services. All raw
requests, responses, failures and console errors remain in [report.json](report.json).

## Attempts and artifacts

- First attempt failed because the deliberately blocked navigation's Chrome
  error-page transition raced with app navigation in the same tab. Preserved in
  `initial-control-navigation-failure.json`; the control now uses a separate tab.
- Second attempt rendered all regions with zero external application requests,
  but strict failure accounting counted the cancelled status request as failure.
  Preserved in `strict-status-cancellation-failure.json`.
- Final attempt passed with the explicit cancellation classification above.
- `archive-integrity.json` rechecks all three hashes, sizes and structures after
  testing. Production catalog remains empty and all release gates unchanged.
- Screenshots and the request report are committed. Full Playwright trace ZIP
  remains local; `trace-reference.json` records its path, size and SHA-256. It
  embeds map response data, so it is not added to Git.

## Repeat

Start the disposable test server with its temporary catalog and installed
candidates, then run from the repository root (no dependency installation):

```bash
PLAYWRIGHT_MODULE="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs" \
CHROME_PATH='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' \
MAP02_OUTPUT=/private/tmp/map02-isolation-repeat \
/Volumes/OFFLINE-KIT/offline-kit/.build-tools/bin/node scripts/validate_map02_isolation.mjs
```

Use a new output directory to preserve previous runs. The runner creates and
closes its own browser, never installs/removes packages, and returns nonzero
for failed isolation/render checks. The disposable server was stopped after
this session. No network settings were changed, and no candidates published.
