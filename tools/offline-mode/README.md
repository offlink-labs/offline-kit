# Offline Mode policy prototype

This prototype supervises the SSD wrapper and verifies ownership of its private model endpoint. It is not packaged or deployed to the installed editions. The endpoint changes start from release commit `dd9c3e8fa24eb37ea668e0e61eae3fd44c6a47c8`; the historical lifecycle record below covers the earlier implementation.

## Current startup gate

The current checkout refuses Offline Mode startup before launching a browser, backend or model. The shared local-capability policy is implemented, but trusted native browser enforcement is not available in this build. No environment flag or JSON status file can enable it. Installed SSD wrappers and the normal application launchers are unchanged.

A disposable experiment applied the existing macOS network restriction to Chromium while keeping Chromium's own sandbox enabled. Chromium's network-service and helper sandboxes failed to initialize. The chosen path is a gated native network-filter integration. Chromium's sandbox remains enabled; no system filter, firewall rule, extension or enrollment was installed.

[Native integration status and acceptance contract](native/README.md) describes the inactive adapter, admission requirements and remaining work. Do not treat the historical browser results below as qualification of the new native filter.

## Shared capability policy

`packages/contracts/offline-capabilities.json` defines local API routes and network roles. The API boundary rejects online operations, external app handoffs and unknown routes before handlers run. Browser request filtering and the backend Python audit guard use the same policy. The backend permits only the owned model endpoint; its inherited macOS policy also denies nonloopback TCP and UDP in native children.

The native Swift decision engine reads the same contract. Its fixture tests cover exact loopback destinations, process audit tokens, short leases, expiry and revocation. The provider adapter is type-checked but always rejects activation. Browser-wide enforcement, authenticated native control and complete process admission remain unqualified.

Run these checks with disposable state:

```sh
python3 -B -m unittest discover -s tests -p test_offline_policy.py -v
python3 -B tests/ui/check_native_offline_policy.py
python3 -B tests/ui/check_offline_policy_boundary.py --output /private/tmp/offline-boundary.json
python3 -IB tests/ui/check_offline_backend_policy.py \
  --model-store /Volumes/OFFLINE-KIT/offline-kit/models/ollama \
  --output /private/tmp/offline-backend.json
```

The first command tests capability denial and the startup gate. The native check compiles the inactive adapter and runs policy fixtures without registering it. The OS check tests backend/model restrictions with local controls. The final command requires the existing test environment and model blobs; it verifies local inference and cleanup without launching a browser.

## Startup and shutdown

The browser controller waits up to 45 seconds for backend readiness, or 150 seconds when running the optional inference check. Model readiness polling has a 30-second budget; server startup has a 12-second deadline. The outer readiness deadline also covers a stalled startup request. Once ready, the backend polls the model supervisor and server thread every 100 ms while its control pipe is idle. EOF requests shutdown.

A separate supervisor owns each backend and model process group. Only the owner holds the write end of a private pipe. The supervisor receives EOF if that owner exits or receives SIGKILL, then sends TERM to the child group and escalates to KILL if needed. The model and its descendants never inherit the private pipe. Child exit status reaches the owner through the supervisor.

The backend supervisor allows 20 seconds for cleanup; the model supervisor allows two seconds. The browser controller gives its supervisor 25 seconds to finish before starting TERM/KILL fallback. These budgets leave time for server shutdown, which requests graceful exit, then force_exit, and reports a thread that remains alive. Once cleanup begins, repeated termination signals no longer interrupt it; the supervisor still enforces the cleanup deadline. Permission errors for live process groups and nonzero supervisor cleanup exits remain errors.

The supervisor itself must remain alive to provide this containment. Simultaneous KILL of a supervisor and its owner, or descendants that deliberately create a new process group, are outside this prototype's guarantee. Browser-wide egress and capability-policy integration still need review before release integration.

## Model endpoint ownership

The model binds `127.0.0.1:0` itself, letting macOS assign an available port. The backend identifies the model supervisor's sole child through native process inspection, then reads that child's listening socket with `lsof`. It pins the child PID and port for the session. There is no reserve-and-release port window or global socket monkeypatch.

Before sending discovery requests or prompts, the transport checks the listener owner and the server side of the accepted TCP connection. An unrelated listener, wildcard or IPv6 listener, changed child, ambiguous socket record, or unavailable ownership inspection stops the request. The accepted connection check covers a listener replacement between the initial check and connection. Requests do not fall back to the normal Ollama ports or follow redirects. Transport ownership failures return a safe unavailable response, and failed chat exchanges are not saved.

Chat and repository questions receive this transport explicitly through the existing answer adapter. Normal launcher behavior is unchanged. These checks rely on macOS process and socket observations and a live supervisor; they do not defend against a compromised operating system or a malicious model process. This implementation remains an unpackaged prototype.

Run the ownership regressions with:

```sh
python3 -B -m unittest discover -s tests -p test_offline_model_endpoint.py -v
```

The historical lifecycle record below describes the earlier revision. The endpoint implementation and its tests have a separate [validation record](endpoint-validation.json).

## Run disposable validation

Use a Python environment with the web dependencies and Playwright available under isolated mode. The host must already have Playwright Chromium and Ollama. Build the frontend with the repository's verified offline toolchain first. The validation copies and verifies the existing `gemma3:1b` blobs into a temporary workspace, uses a temporary browser profile and model home, then removes that state. It downloads no models and leaves installed user data untouched.

```sh
python3 -B -m unittest discover -s tests -p test_offline_mode_lifecycle.py -v
python3 -IB tests/ui/check_offline_mode_lifecycle.py \
  --model-store /Volumes/OFFLINE-KIT/offline-kit/models/ollama \
  --output /private/tmp/offlink-lifecycle-results.json
```

The end-to-end check exercises local inference and browser closure, backend KILL, model KILL, browser-controller KILL and backend KILL during startup. Each case checks for surviving observed descendants and open UI listeners. Normal browser closure must also finish without tracebacks or error logs. These tests need local process-table access and permission to run the macOS sandbox.

`--fixture-root` is restricted to temporary directories. `--smoke-check` checks model inference, model discovery, blocked actions and an external browser request. The existing `--check` also exercises translation; the lifecycle fixture does not supply translation packages.

## Validation record

The historical lifecycle run passed 1,838 repository tests with no skips, 17 lifecycle regressions (included in that count), 49 separate updater tests and five real browser/model scenarios. All observed descendants stopped; both UI listeners closed in every case that reached readiness. The verified offline frontend build, both handbook source checks, read-only plans, inventory, traceability and release scan also passed.

The recorded run uses copied local dependencies and model blobs on the current macOS host. Its scope is software validation, not physical or independent acceptance. The [portable validation record](validation.json) includes results, dependency versions, source hashes and open gates. Full local logs remain under `development/qualification/offline-mode-lifecycle` on the SSD. No release archive was rebuilt or published. The pending #40 branch and frozen RC3 remain unchanged.

Production enrollment, physical trials and independent acceptance remain open. Before integration, review the branch and its evidence, resolve the remaining browser-network findings, and decide how the wrapper will enter the supported package and launcher paths.

## Historical installed wrapper usage

Double-click **Offline Kit Offline Only.command** or **Offline Kit Library Offline Only.command** in Finder. Use the new Chromium window. Keep the SSD connected until you close that window and the command finishes. Close the normal app first to avoid overlapping sessions.

These commands run the installed code with your existing library and local model files. They require the offlink-test account's Python 3.13 test environment, its Playwright Chromium installation, local Ollama, and the SSD mounted at /Volumes/OFFLINE-KIT. They stop if the macOS network restriction cannot be applied. They do not change system firewall or proxy settings.

The backend and private model service inherit a macOS loopback-only IP policy. The private browser retains Chromium's sandbox. Its page requests are restricted to the two temporary local listeners, with service workers, WebSockets, external links and external name resolution restricted. Browser-level filtering is distinct from a machine-wide firewall. Avoid opening other apps or browsers for private material.

Cloud integration, online downloads, repository cloning and external handoffs are unavailable in this mode. Some controls can remain visible and return an offline-mode error. Local changes and conversations may persist on the drive. The regular .app launchers keep their normal online capabilities. No 24-hour test is scheduled.
