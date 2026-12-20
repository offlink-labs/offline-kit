# Gated native Offline Mode integration

This directory prepares a native network-filter path while preserving Chromium's sandbox. It does not install, register or activate a NetworkExtension. Production enrollment stays disabled.

## Implemented and tested

- The Python API, page-request checks, backend audit guard and Swift network decision engine share `packages/contracts/offline-capabilities.json`.
- Browser-role network decisions permit TCP only to the exact IPv4 loopback UI and reader bindings. Backend and model roles have separate bindings. Unknown roles, hosts, ports and protocols are denied.
- The Swift lease requires a matching process audit token and policy ID, monotonic freshness, a lifetime of no more than five seconds, and no revocation. These are decision fixtures, not a trusted admission channel.
- `FilterDataProvider.swift` adapts NetworkExtension flow metadata to those decisions. Its activation entry point always returns an error; unsolicited flows default to denial. Nothing in this directory enables it.
- The browser entry point refuses startup before importing Playwright or starting any child. Environment variables, proxy settings and status files cannot satisfy this gate.

Apple exposes per-process audit tokens on filter flows and a data-provider interface for flow decisions. The adapter uses those interfaces; local type checking does not establish system behavior. [Flow identity](https://developer.apple.com/documentation/networkextension/nefilterflow/sourceprocessaudittoken) · [Data provider](https://developer.apple.com/documentation/networkextension/nefilterdataprovider)

## Why the browser gate remains closed

The disposable inherited-sandbox experiment failed with Chromium sandbox initialization errors. It did not produce a usable protected browser. Chromium applies its own process sandboxes, so disabling them to make an outer policy work is outside this design. [Chromium sandbox design](https://chromium.googlesource.com/chromium/src/sandbox/+/refs/heads/main/mac/)

The native adapter has a prepared-session lifecycle and an authenticated XPC connection owner. It has no activation manifest, entitlement, production signing identity, installation command or installed listener. Its fixture results cannot authorize browser launch. The gate must remain closed until all requirements below are implemented and observed.

## Session protocol

[The native session protocol](SESSION_PROTOCOL.md) adds ordered, bounded messages, exact acknowledgements and terminal lease invalidation. Its peer verifier checks the OS-associated XPC sender against a locally pinned signing requirement. Disposable state-machine fixtures and ad-hoc signed XPC processes exercise authentication in both directions and channel interruption. The owned-child broker, lifecycle teardown and simulated flow revocation have disposable tests. Browser helper coverage and OS packet containment remain unqualified. Every acknowledgement reports enforcement unavailable.

## Required before enabling a session

1. Authenticate both ends of a native controller/provider channel using OS audit identity and pinned code-signing requirements. Production identity selection and enrollment remain separate gates. Do not accept a caller-supplied PID, bundle ID, JSON receipt or `active` flag as proof.
2. Admit the browser and every networking helper before their first flow. Bind full process identities, including PID-reuse protection, to a session and policy revision. Demonstrate race-free child admission. Positively identified unrelated applications must remain unaffected; uncertain managed traffic must be denied.
3. Create an initially denied native scope before resuming the browser. Add only the observed UI/reader bindings and verified backend/model bindings. Keep Chromium's sandbox enabled and retain the Python and route checks as additional boundaries.
4. Enforce short leases against a monotonic clock. Revocation, timeout, controller exit, provider restart and workspace loss must block existing flows as well as new ones. Prove OS behavior during provider failure; process termination alone is not evidence that a traffic window cannot occur.
5. Report ready only after the provider acknowledges the exact policy, identities and bindings. Keep every unavailable or ambiguous state fail-closed. Replace the hard-disabled Python gate only with this authenticated session implementation.
6. Repeat disposable connected/control/disconnected observations covering page requests, browser helpers, DNS, TCP, UDP, WebRTC, redirects, external protocols and failed startup. Inject a forbidden destination and require the checker to fail. Include packets and process attribution; do not promote these policy fixtures to #38 acceptance.

## Evidence boundaries

The native tests compile the production adapter, exercise policy decisions, verify real suspended-child identities and run disposable authenticated lifecycle exchanges. The flow-drop callbacks are simulated. Constructing the NetworkExtension provider in a standalone test process crashed; its SDK integration remains type-checked only until an extension test setup is provisioned. The OS probe verifies inherited restrictions for backend/model processes, not Chromium. The backend integration probe copies verified model blobs and checks inference, route denial and cleanup. The full browser lifecycle harness is intentionally blocked by the native startup gate in this revision; earlier #63/#64 results remain historical evidence.

#40 and RC3 are preserved. Production enrollment, physical trials, independent acceptance, exact-candidate qualification and publication remain open. No host-wide firewall or proxy settings are changed.
