# Rollback compatibility fixture

`rollback-baseline.tar.gz` contains 21 application source files from the earlier
M6 baseline, without Git metadata, author information, configuration secrets or
runtime data. The adjacent JSON records its source revision, archive SHA-256 and
per-file SHA-256 values. Original project source remains under the root LICENSE.

This is a test fixture, not a deployable release. The rollback harness verifies
it before running it in a disposable synthetic workspace with Python network
connections denied. It checks that a candidate version can preserve existing
catalog sources, conversation history and settings through an upgrade/rollback.
It does not certify arbitrary older versions or dependency downgrades.

The archive is deterministic: sorted regular-file members, neutral ownership,
zero timestamps and gzip with a zero timestamp. Its presence allows CI to test
rollback compatibility in a fresh one-commit repository.
