# Gated browser helper admission: implementation boundary

Source reviewed: release `217520235e80bf10f8298975607213df07a0dd35`.

The current broker launches suspended children that it owns, verifies their complete audit tokens and code signatures, and seals a fixed roster before preparing a session. Chromium launches additional helpers after it resumes. `SessionGrant.tokens` is fixed through prepare and renew, and the provider denies any flow whose source token is absent. The Python browser entry stops before launch. The desktop launcher has no native session route. These properties keep activation gated but do not admit Chromium helpers.

A safe implementation needs a trusted process creation event source associated with the browser root before any child can run. The source must deliver the child's complete audit token, its parent's complete audit token and executable identity without a PID lookup. A child can enter a proposed roster only when its parent is already admitted, its code satisfies a pinned requirement, and the event source reports it before the child can create traffic. Exit and replacement events must revoke the old token. Lost events, overflow, source interruption, unknown helpers and helper races must tear down the session and drop existing flows. The provider must acknowledge a new roster before any helper is resumed; a controller message cannot add tokens by itself. A new session epoch is likely necessary because the current protocol freezes grants.

The controller/launcher bridge must request the native session before starting the browser, confirm enforcement readiness from an active provider, and stop the browser on timeout or any error. Current `enforcementReady` is always false, `startFilter` returns an error and `require_native_browser_enforcement()` raises. Keep those gates until an entitled provider and event source are provisioned and packet behavior is qualified.

Disposable tests should cover unknown helper, correct signed child, wrong parent, wrong signature, exited child, token replacement, event loss and event queue overflow. Each negative case must prove that the browser never starts or that the session and all retained flows are revoked. Further active-extension tests must observe queued packets, existing-flow drops, provider crash and unrelated applications. Those tests require a separately provisioned macOS test host and approved entitlements. No production key enrollment, physical drive trial or independent reader acceptance is recorded here.

This document records the blocking contract. It is not implementation or release acceptance. The unpublished candidate and RC3 remain unchanged.

## Disposable decision fixture

Run `python3 -B -m unittest discover -s tests -p test_native_helper_events.py -v`. The fixture checks roster decisions for signed children, unknown flows, wrong parent or code, exit, token replacement, event gaps, source loss and overflow. Signature validity and process events are supplied by the test; this does not verify their authenticity, event timing, a live Chromium process, or packet behavior. It is not connected to the launcher or provider.

`HelperAdmission.swift` implements the same fail-closed roster transition in native code. The macOS policy runner type-checks it without fixture flags and runs disposable Swift cases. A helper remains ineligible until an explicit provider acknowledgement; unknown exits, missing event sequence, invalid identity, source loss and capacity overflow close the roster. The acknowledgement method is not connected to an authenticated provider, and the class has no production caller. These tests establish state transitions only.

Any helper exit closes the whole fixture session because per-token flow revocation is not wired. Event sequence numbers here belong to a synthetic contiguous stream. The M1 observation must establish how a trusted source orders fork, exec and exit before those numbers can be used in production. A future acknowledgement must also bind to the exact session and event through an authenticated provider channel.
