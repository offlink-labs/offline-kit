# M7 release-hardening evidence

2026-11-13 development-M5/private-candidate checks. See the
[acceptance record](../../M7_RELEASE_HARDENING.md) and
[release notes](../../releases/v1.3.0-rc.1.md).

- `regression.json`: original local test/check counts and source hashes.
- `hosted-ci.json`: subsequent private PR checks, GNU Make correction, exact
  tested head and hosted run/job outcomes.
- `dependency-audit-before.json`: original pypdf advisory matches before remediation.
- `dependency-audit.json`: current public-coordinate OSV lookup, raw advisory
  matches and exact-build applicability classifications. Incomplete/stale reviews
  fail; this is not a permanent vulnerability-free assertion.
- `npm-build-advisory-reachability.json`: instrumented build and positive-control proof for the
  two retained moderate build-tool matches.
- `security-review.json`: reproduced file/archive/FIFO findings and fixes.
- `node-upgrade.json`, `host-tool-review.json`, `pypdf-upgrade.json`: publisher
  evidence, staged versions, offline build equivalence and bounded review limits.
- `license-review.json`: AGPL-3.0-only selection, private visibility and third-party
  notice/metadata scope.
- `rollback.json`: pinned baseline/candidate/baseline code/data compatibility.

All examples use synthetic content or public dependency metadata. No private
project files, conversation contents, credentials, backup manifests or process
environments are included. Hosted CI has its own explicit record; no M1
hardware pass is inferred.
