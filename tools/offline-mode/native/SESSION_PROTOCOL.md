# Native session protocol

The session protocol includes native state machines and authenticated XPC channel adapters. The installed application starts no XPC listener, activates no filter and cannot use this path to authorize browser startup. A disposable test registers and removes its own temporary launchd service. Production enrollment, physical trials and independent acceptance remain open.

## Peer identity

`OfflinePeer.authenticate` checks the sender associated with a received XPC message using `SecCodeCreateWithXPCMessage` and a locally pinned signing requirement. A locally constructed dictionary, payload identity or missing requirement cannot create an authenticated peer. `ProviderChannel` and `ControllerChannel` apply this check to every received handshake, command and acknowledgement. A session also retains the connection identity; a different connection cannot continue it.

The signing requirement must come from trusted enrollment configuration, never a message field. No production requirements or credentials are supplied. Test identities exist only when compiling with `OFFLINK_PROTOCOL_FIXTURES`. The normal source is separately type-checked without that flag.

Apple documents that [SecCodeCreateWithXPCMessage](https://developer.apple.com/documentation/security/seccodecreatewithxpcmessage(_:_:_:)) identifies the sender using the audit token associated with an XPC message. The local SDK header supplies the same contract. No PID lookup or private audit-token accessor is used.

## Session exchange

1. The local admission broker supplies a frozen snapshot of roles, full process audit tokens and port bindings. The provider validates role names, token lengths and uniqueness, exact binding names, port ranges and collisions. A controller message cannot add a process or change a binding.
2. Each provider session creates fresh epoch and session identifiers, protocol version 1 and policy `offline-local-v1`. The controller must receive this hello from the authenticated provider. The initial handshake expires after five seconds.
3. The controller sends `prepare` with sequence 1, the exact hello and admission snapshot, and a lease lifetime of at most five seconds. The provider sets expiry using its own continuous monotonic clock, which advances during system sleep.
4. The provider echoes the complete accepted command. The controller accepts it only from its authenticated provider, before its conservative local deadline and while that exact command is outstanding. Every acknowledgement has `enforcementReady: false`.
5. `renew` requires the next sequence and the same snapshot before the existing lease expires. Its acknowledgement extends the controller deadline from the original send time, so response latency cannot extend the lease.
6. `revoke`, connection interruption, workspace loss or invalidation closes the session. Invalid messages, wrong peers, replay, sequence gaps, clock rollback and expiry also close it. A closed session cannot be renewed; reconnect requires fresh identifiers and admission.

Messages use bounded JSON with a 64 KiB limit. Session state is protected by a lock, and the controller permits one outstanding command. State and process identities remain in memory; the protocol creates no persisted receipt, log or credential. Error values contain no payload or personal data.

## Disposable checks

Run `python3 -B tests/ui/check_native_offline_policy.py`. The existing macOS CI step runs this command.

The runner type-checks the production sources, then compiles temporary policy and protocol fixture executables. Fixtures cover preparation, renewal beyond the original expiry, revocation, invalidation, wrong peers, altered acknowledgements, unknown processes, role/binding changes, stale epochs, replay, ordering, malformed/oversized messages, expiry and clock rollback. Local XPC dictionaries and strings are rejected by the real authentication entry point. Positive peer identities in these state-machine tests are synthetic. The separate live transport test supplies cross-process evidence.

Run `python3 -B tests/ui/check_native_session_transport.py --output /private/tmp/native-session-transport.json` for the live transport check. It compiles temporary executables, signs them ad hoc, pins their exact code hash and registers a uniquely named launchd fixture in the current GUI domain. It exercises both peer-authentication directions, normal prepare/renew/revoke, reconnect, replay, oversized input, expiry and provider interruption. It removes the service and verifies removal in a `finally` block. No production key, account or NetworkExtension enrollment is used.

The fixture reports success only when a negative case reaches its intended stage. After killing the disposable provider, it checks controller invalidation and a new authenticated connection. This proves control-channel behavior; it does not prove packet containment after a filter crash.

## Owned process admission

`ProcessAdmission` launches only children it owns, using an absolute executable path and `POSIX_SPAWN_START_SUSPENDED`. It obtains the child's complete audit token through its OS task-name port, checks the pinned signing requirement against that token and rechecks the identity before recording it. Missing task access, mismatched code, malformed inputs and invalid roles fail closed. The broker accepts no PID or audit-token admission request from the controller.

A sealed roster contains at most 64 owned processes. Its roles and bindings must match the shared policy, and it cannot gain new members. The lifecycle checks current audit identity and code validity while monitoring the session. Production code has no child-resume method. Only the fixture build can resume its disposable child. Teardown kills and reaps owned children; the embedding host must leave child reaping exclusively to this broker. No signal is sent to a caller-supplied PID.

This covers explicitly launched children. Chromium's internally spawned helpers are not automatically admitted. Unknown tokens are denied, and a new roster requires a new session. Browser helper discovery, race-free admission throughout the browser process tree and supported signing requirements remain required before activation. Task-port access may be unavailable for some production executables; the broker then rejects startup. The [helper admission boundary](HELPER_ADMISSION.md) records the process-event contract and failure checks needed before launcher integration.

## Lifecycle and existing flows

`NativeSessionLifecycle` owns the admission broker, provider channel, flow table and a 100 ms watchdog. The initial handshake has a five-second deadline. Session leases use the existing continuous monotonic clock and expire even without new traffic. Authentication failure, malformed commands, revocation, lease expiry, clock rollback, workspace loss and teardown close the session and reap owned children. `NativeProviderConnection` routes XPC interruption and invalidation into this teardown path.

`ManagedFlows` retains identity and destination metadata for at most 4,096 flows; it stores no payload. A full table or duplicate flow identifier closes the table. Session invalidation drops all retained flows. A completed flow is released after both directions finish. Data decisions retain a generation identifier, so a decision for a removed flow cannot authorize or remove a replacement record with the same flow ID.

The prepared `OfflineFilterDataProvider` adapter routes new-flow and data callbacks through that lifecycle. Permitted flows request continued filtering in both directions; each data callback rechecks the session and passes only that callback's bytes. Revocation queues a terminal drop for retained socket flows using Apple's [flow-update API](https://developer.apple.com/documentation/networkextension/nefilterdataprovider/update(_:using:for:)), outside the provider callback. These calls are type-checked against the SDK. Their effect on queued packets, timing and provider failure requires an active extension test setup.

Run `python3 -B tests/ui/check_native_session_lifecycle.py --output /private/tmp/native-session-lifecycle.json` for disposable admission and lifecycle checks. The runner signs its own executable ad hoc, starts suspended fixture children and registers temporary launchd services. It tests real XPC preparation followed by revoke, expiry, disconnect, workspace loss and startup timeout. Revoke and workspace-loss checks use five-second leases and require teardown within four seconds of preparation, before the client disconnects. The disconnect check keeps the client process alive until server teardown is observed within the same window. The expiry case uses a half-second lease. Disposable copies with workspace or disconnect teardown omitted pass the older checks but fail these strengthened checks. Flow-drop callbacks are simulated. All fixture services are removed; no model, browser, user workspace or production enrollment is used.

## Still required before activation

The prepared adapter has lifecycle and connection hooks, but no installed listener or activation configuration. The desktop launcher does not call these native hooks. `startFilter` still returns an error and the Python browser entry still exits before creating a child. Every protocol acknowledgement continues to report enforcement unavailable.

Provisioned tests must establish browser helper admission, unrelated-application behavior, flow-update ordering, actual packet revocation and provider-crash containment. The standalone SDK provider-construction attempt crashed, so production adapter runtime behavior is not claimed from the disposable harness. Completing this slice does not close #38 or qualify browser-wide traffic restrictions.

Preserve #40 and RC3. Production enrollment, physical trials, independent acceptance and publication remain open.
