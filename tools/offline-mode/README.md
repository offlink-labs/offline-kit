# Offline Mode lifecycle prototype

This branch adds lifecycle supervision to the SSD wrapper. It is not packaged or deployed to the installed editions. The base is release commit `e38b580136e3dca7fa84d8eead33af4d15c33813`.

## Startup and shutdown

The browser controller waits up to 45 seconds for backend readiness, or 150 seconds when running the optional inference check. Model readiness polling has a 30-second budget; server startup has a 12-second deadline. The outer readiness deadline also covers a stalled startup request. Once ready, the backend polls the model supervisor and server thread every 100 ms while its control pipe is idle. EOF requests shutdown.

A separate supervisor owns each backend and model process group. Only the owner holds the write end of a private pipe. The supervisor receives EOF if that owner exits or receives SIGKILL, then sends TERM to the child group and escalates to KILL if needed. The model and its descendants never inherit the private pipe. Child exit status reaches the owner through the supervisor.

The backend supervisor allows 20 seconds for cleanup; the model supervisor allows two seconds. The browser controller gives its supervisor 25 seconds to finish before starting TERM/KILL fallback. These budgets leave time for server shutdown, which requests graceful exit, then force_exit, and reports a thread that remains alive. Permission errors for live process groups and nonzero supervisor cleanup exits remain errors.

The supervisor itself must remain alive to provide this containment. Simultaneous KILL of a supervisor and its owner, or descendants that deliberately create a new process group, are outside this prototype's guarantee. Browser-wide egress, model listener ownership and capability-policy integration still need review before release integration.

## Run disposable validation

Use a Python environment with the web dependencies and Playwright available under isolated mode. The host must already have Playwright Chromium and Ollama. Build the frontend with the repository's verified offline toolchain first. The validation copies and verifies the existing `gemma3:1b` blobs into a temporary workspace, uses a temporary browser profile and model home, then removes that state. It downloads no models and leaves installed user data untouched.

```sh
python3 -B -m unittest discover -s tests -p test_offline_mode_lifecycle.py -v
python3 -IB tests/ui/check_offline_mode_lifecycle.py \
  --model-store /Volumes/OFFLINE-KIT/offline-kit/models/ollama \
  --output /private/tmp/offlink-lifecycle-results.json
```

The end-to-end check exercises local inference and browser closure, backend KILL, model KILL, browser-controller KILL and backend KILL during startup. Each case checks for surviving observed descendants and open UI listeners. These tests need local process-table access and permission to run the macOS sandbox.

`--fixture-root` is restricted to temporary directories. `--smoke-check` checks model inference, model discovery, blocked actions and an external browser request. The existing `--check` also exercises translation; the lifecycle fixture does not supply translation packages.

## Validation record

The final run passed 1,837 repository tests with no skips, 16 lifecycle regressions (included in that count), 49 separate updater tests and five real browser/model scenarios. All observed descendants stopped; both UI listeners closed in every case that reached readiness. The verified offline frontend build, both handbook source checks, read-only plans, inventory, traceability and release scan also passed.

The recorded run uses copied local dependencies and model blobs on the current macOS host. Its scope is software validation, not physical or independent acceptance. The [portable validation record](validation.json) includes results, dependency versions, source hashes and open gates. Full local logs remain under `development/qualification/offline-mode-lifecycle` on the SSD. No release archive was rebuilt or published. The pending #40 branch and frozen RC3 remain unchanged.

Production enrollment, physical trials and independent acceptance remain open. Before integration, review the branch and its evidence, resolve the remaining network and listener-ownership findings, and decide how the wrapper will enter the supported package and launcher paths.

## Existing installed usage

Double-click **Offline Kit Offline Only.command** or **Offline Kit Library Offline Only.command** in Finder. Use the new Chromium window. Keep the SSD connected until you close that window and the command finishes. Close the normal app first to avoid overlapping sessions.

These commands run the installed code with your existing library and local model files. They require the offlink-test account's Python 3.13 test environment, its Playwright Chromium installation, local Ollama, and the SSD mounted at /Volumes/OFFLINE-KIT. They stop if the macOS network restriction cannot be applied. They do not change system firewall or proxy settings.

The backend and private model service inherit a macOS loopback-only IP policy. The private browser retains Chromium's sandbox. Its page requests are restricted to the two temporary local listeners, with service workers, WebSockets, external links and external name resolution restricted. Browser-level filtering is distinct from a machine-wide firewall. Avoid opening other apps or browsers for private material.

Cloud integration, online downloads, repository cloning and external handoffs are unavailable in this mode. Some controls can remain visible and return an offline-mode error. Local changes and conversations may persist on the drive. The regular .app launchers keep their normal online capabilities. No 24-hour test is scheduled.
