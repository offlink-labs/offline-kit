# Disposable APFS disconnect test

Scope is the 128 MB image `offlink-fault-test.dmg`, mounted as `OFFLINK-FAULT-TEST` from image device disk9. It contains only synthetic data. The test creates a known source file and a small committed index, then starts a repeated synthetic index update. The injected fault detaches only disk9 while a write is active. No physical kit drive is unplugged or ejected.

Before the fault, record image path, device identity, contents and SHA-256 values. Abort if disk9 is no longer the image device, if the mount has unrelated files or open processes, or if the source changes unexpectedly. After detach, require the writer to fail without writing to a host fallback path. Reattach the image, run filesystem verification, compare the authoritative source and last committed index. If the pending index is incomplete, rebuild it from the source. Record exact damage or data loss, then perform a simple search against the recovered index.

This image test establishes one interrupted-write recovery scenario. It does not stand in for a physical disconnect on disposable external hardware or the complete Offline Kit Search and Chat flow.
