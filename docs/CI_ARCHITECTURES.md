# CI architecture coverage

General push and pull-request checks run on Ubuntu 24.04 and macOS 15 Intel
(`macos-15-intel`). Intel CI covers macOS APIs and shell behavior; it does not
add Intel product support. Production startup still requires Apple Silicon.
The discovery fixture isolates that guard, and a separate test verifies its
ARM acceptance and Intel rejection.

## Hosted ARM validation deferred — 2026-11-23

The user approved temporarily removing the separate hosted ARM workflow from
PR #69 and revisiting it later. GitHub's `macos-15` pool repeatedly failed to
allocate a runner; the separate trial remained queued without executing any
steps. This is an infrastructure limitation, not a passing ARM test result.

Evidence:
- ARM allocation trial: archived development record
- Successful Intel trial: archived development record
- Implementation and decision: archived development record

The Intel trial passed all 613 tests, architecture assertions, dependency
installation, release checks and rollback rehearsal. Ubuntu, frontend and
advisory checks also passed. Hosted ARM execution is now a documented coverage
gap and is not an automated PR requirement during this deferral. The previous
proposal for a required hosted ARM release check is deferred as well.
Physical 8 GB M1 offline, SSD/remount and performance acceptance remains
separate and is not waived by this decision. Intel CI does not establish
native ARM runtime, binary compatibility or target-device performance.

## Revisit and restoration

Revisit when GitHub's ARM pool reliably provisions runners, when an alternative
ARM runner is available, or before the next release candidate, whichever comes
first. At that review:

1. Trial a native ARM runner and record queue time and completion results.
2. Restore a separate workflow asserting runner, OS-process and Python ARM64
   architecture, running the full suite and release/rollback checks.
3. Require a successful result for the release commit before treating hosted
   ARM coverage as restored. Queued, cancelled and skipped jobs are not passes;
   do not mask failures with `continue-on-error`.

No automatic reminder or new runner service was configured. No repository
branch-protection settings were changed; GitHub reports that these features
require a plan upgrade for this private repository.
