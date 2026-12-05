# M7 — Hosted CI validation

Date: 2026-11-13 (America/New_York).
Private PR #25 targets
`main` from `codex/m7-m1-provisioning`. Repository visibility remains private;
no merge, tag or release was performed.

## Failure and correction

Initial head `1132896` passed frontend, advisory and macOS checks, but Ubuntu
reported 18 test/subtest failures caused by one Makefile path-resolution bug.
GNU Make 4.x preserved the escaped hash in a Bash parameter expansion inside
`$(shell)`; Bash rejected it as `bad substitution`. GNU Make 3.81 on macOS
removed that escape, which is why the local tests had passed.

Commit `c8735f9` replaces that expression with conditional Bash substring
slicing. It removes only the leading separator inserted by old Make while
preserving apostrophes, repeated spaces, and absolute/relative checkout paths.
The existing portability, build-tool, eject and read-only command tests cover
the affected behavior; none were disabled or weakened.

## Passing hosted checks

The PR runs below passed for head
`c8735f98e208200f2d3b8d0a80877a2c0acb08a9` against `main`:

| Check | Result |
| --- | --- |
| Offline checks, Ubuntu 24.04 | 274 discovered: 271 passed, three explicitly allowed macOS-only skips; 7.691 seconds |
| Same workflow, macOS 15 | 274 passed, zero skips; 9.499 seconds |
| Frontend build | Verified npm setup, locked install, TypeScript/Vite build, bundled licenses passed |
| Dependency advisories | Public-coordinate lookup and exact-input applicability policy passed |

Both OS jobs also passed release/license guards, pinned M6/candidate/M6 rollback,
shell syntax, `make plan`, and `make content-plan PROFILE=starter`. The local
isolated Python 3.12.16 suite passed all 274 tests in 39.638 seconds under macOS
OS network denial after the fix. Hosted runners use network access to acquire
locked build/test dependencies; this is separate from local OS-denied evidence.

The two npm tool advisory matches remain explicitly recorded as unreachable
for the bound build paths; they are not patched. The applicability review expires
2026-12-13 and fails on changed inputs or new/incomplete findings.

[Machine-readable results](evidence/m7-release-hardening/hosted-ci.json) retain
the exact tested head, run/job IDs and step outcomes. This evidence is added in
a subsequent documentation-only commit, whose final CI links are saved in the
PR description. Earlier local evidence retains its original snapshot hashes.

## Developer-tools follow-up — 2026-11-14

Head `75f0943` adds first-run CLT readiness and verified offline/explicit online
setup guidance, plus the user's successful M1 CLT and 13/13 inventory report.
All push and PR workflows passed without failures or further code changes.
macOS: **287 passed, zero skips**; Linux: **284 passed, three expected macOS-only
skips**. Frontend, dependency/license, rollback, shell and planning checks passed.
See the [follow-up evidence](evidence/m7-developer-tools/README.md) for exact
head, run/job IDs and timings. Final evidence-commit checks are saved in PR #25.

## Acceptance outcome

[M1 functional acceptance](M7_M1_ACCEPTANCE.md) passed by user report on
2026-11-14, including disconnected rebuild, runtime, second-account and physical
SSD recovery. Final code review passed and the user authorized completion of the
proposed merge steps. PR #25 merged as `4ac1382`; final-head and post-merge CI
passed as recorded in the PR. The later [measured M1 review](M7_M1_ACCEPTANCE.md)
closes the quantitative acceptance gap with a documented warning-pressure/swap
caveat. M7 acceptance is complete. The measurement helper and final evidence
follow-up have their own passing hosted checks below. Their exact final-head
checks and merge outcome are recorded in PR #26. No release/tag is included.

## Final acceptance follow-up — 2026-11-14

The earlier documentation-only follow-up recorded functional M1 results and
preserved the then-open measurement gap. The later measured report closes it. See [final local evidence](evidence/m7-final/README.md).
The exact final-head hosted workflow results and merge outcome are saved in
PR #25, avoiding a
self-referencing evidence commit. Earlier head-specific CI records above remain
historical.

## Measurement closeout — PR #26

Head `7d610856542db2837dd2e3394dcf7f0d37a5f71e` passed all six push/PR workflows:

| Check | PR run | Push run |
| --- | --- | --- |
| Linux/macOS tests, release guards and rollback | 43628151933 | 43628107408 |
| Frontend build | 43628151925 | 43628107387 |
| Dependency advisories | 43628151940 | 43628107356 |

macOS: **304 passed, zero skips, 11.623 seconds**. Linux: **301 passed, three
expected macOS-only skips, 9.082 seconds**. No CI failures or code changes were
required. The shell launcher without HTTPX is covered on both systems.
Release/license, rollback, shell syntax and planning steps passed on both systems.

[Machine-readable evidence](evidence/m7-m1-acceptance/hosted-ci.json) retains the
tested implementation head. This subsequent documentation-only closeout commit
gets its own final checks; exact final-head and post-merge results are recorded in
private PR #26.
The user authorized merge after green checks and SSD synchronization.

Normal runtime configuration, model retention/context settings, bootstrap and
regular UI launcher are unchanged from merged M7 implementation `4ac1382`.
The documented warning-pressure/swap caveat remains. No tag, publication or
visibility change is included.
