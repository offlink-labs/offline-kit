# Native session protocol

The session protocol is implemented as a native state machine with disposable fixtures. It does not start an XPC listener, activate a filter or authorize browser startup. Production enrollment, physical trials and independent acceptance remain open.

## Peer identity

`OfflinePeer.authenticate` checks the sender associated with a received XPC message using `SecCodeCreateWithXPCMessage` and a locally pinned signing requirement. A locally constructed dictionary, payload identity or missing requirement cannot create an authenticated peer. The transport must apply this check to every controller and provider message. A session also retains the connection identity; a different connection cannot continue it.

The signing requirement must come from trusted enrollment configuration, never a message field. No production requirements or credentials are supplied. Test identities exist only when compiling with `OFFLINK_PROTOCOL_FIXTURES`. The normal source is separately type-checked without that flag.

Apple documents that [SecCodeCreateWithXPCMessage](https://developer.apple.com/documentation/security/seccodecreatewithxpcmessage(_:_:_:)) identifies the sender using the audit token associated with an XPC message. The local SDK header supplies the same contract. No PID lookup or private audit-token accessor is used.

## Session exchange

1. The future admission broker supplies a frozen snapshot of roles, full process audit tokens and port bindings. The provider validates role names, token lengths and uniqueness, exact binding names, port ranges and collisions. A controller message cannot add a process or change a binding.
2. Each provider session creates fresh epoch and session identifiers, protocol version 1 and policy `offline-local-v1`. The controller must receive this hello from the authenticated provider. The initial handshake expires after five seconds.
3. The controller sends `prepare` with sequence 1, the exact hello and admission snapshot, and a lease lifetime of at most five seconds. The provider sets expiry using its own continuous monotonic clock, which advances during system sleep.
4. The provider echoes the complete accepted command. The controller accepts it only from its authenticated provider, before its conservative local deadline and while that exact command is outstanding. Every acknowledgement has `enforcementReady: false`.
5. `renew` requires the next sequence and the same snapshot before the existing lease expires. Its acknowledgement extends the controller deadline from the original send time, so response latency cannot extend the lease.
6. `revoke`, connection interruption, workspace loss or invalidation closes the session. Invalid messages, wrong peers, replay, sequence gaps, clock rollback and expiry also close it. A closed session cannot be renewed; reconnect requires fresh identifiers and admission.

Messages use bounded JSON with a 64 KiB limit. Session state is protected by a lock, and the controller permits one outstanding command. State and process identities remain in memory; the protocol creates no persisted receipt, log or credential. Error values contain no payload or personal data.

## Disposable checks

Run `python3 -B tests/ui/check_native_offline_policy.py`. The existing macOS CI step runs this command.

The runner type-checks the production sources, then compiles temporary policy and protocol fixture executables. Fixtures cover preparation, renewal beyond the original expiry, revocation, invalidation, wrong peers, altered acknowledgements, unknown processes, role/binding changes, stale epochs, replay, ordering, malformed/oversized messages, expiry and clock rollback. Local XPC dictionaries and strings are rejected by the real authentication entry point. Positive peer identities in these state-machine tests are synthetic; they do not prove an authenticated cross-process exchange.

## Still required before activation

A live XPC transport must authenticate every message in both directions, enforce the size limit before copying a payload, serialize its connection lifecycle and invalidate the session on transport errors. A provisioned disposable signing test must prove positive and negative peer authentication across real processes. The process-admission broker must establish identities before first network activity. Existing-flow revocation and provider-failure containment need OS-level observations.

The fixture decision method is not wired to `FilterDataProvider`. Its `startFilter` still rejects activation, and the Python browser entry still exits before creating any child. Completing this protocol does not close #38 or qualify browser-wide traffic restrictions. Preserve #40 and RC3; keep enrollment, physical trials, independent acceptance and publication open.
