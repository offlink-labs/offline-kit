# M7 target-M1 measurement evidence

The user supplied `report.json` after the successful target-M1 run on
2026-11-14 at 13:24 EST (18:24 UTC). The original report bytes are preserved;
`review.json` records their SHA-256 and independent consistency checks. All 42
input hashes match the reconnected SSD's code, compiled UI and configuration,
including the corrected launcher. Group peaks were recomputed from the 15
samples, and before/after values match the endpoints. No counter errors or
missing physical-footprint readings were recorded.

The report contains only fixed check outcomes, measurements and input hashes;
no prompts/answers, personal source data, credentials or machine identifiers.
It is measured M1 evidence, distinct from the earlier M5 development runs.
Network disconnection remains operator-confirmed.

Acceptance is complete for the recorded synthetic workflow with a documented
memory caveat: pressure changed from normal to warning and remained warning
at the final sample; swap increased by 629.13 MiB. No critical level was sampled,
all five requests succeeded, and the user reported successful completion. This
meets the previously defined functional/usability gate without inventing a new
numerical latency or swap threshold. It does not establish pressure recovery,
large-library capacity, long-session behavior or absolute memory peaks.

See [the acceptance review](../../M7_M1_ACCEPTANCE.md) for the tables and scope.
The launcher correction removes a test-only `httpx` requirement; the new
regression test uses a synthetic environment with FastAPI/Uvicorn and no HTTPX.
The helper and this follow-up are local working-tree changes, not a new hosted-CI,
commit, merge, tag or publication claim.

## Follow-up local verification

`local-validation.json` records **304 tests passed, zero skips, 36.800 seconds**
on the development M5 with OS networking denied, including the 17 measurement
checks. The launcher test verifies that a synthetic runtime with FastAPI/Uvicorn
and no HTTPX starts capture successfully. Release/license guards, shell syntax,
read-only plans, whitespace checks and updated document links also passed.
No additional M1 run or production service launch was performed during review.

## Hosted closeout

The later `hosted-ci.json` records passing PR #26 and push workflows for the
measurement implementation. The original report/review/local-validation files
retain their historical contents and hashes. Final-head checks, merge outcome and
SSD synchronization are recorded in [PR #26](https://github.com/offlink-studio/offline-kit/pull/26).
Normal runtime settings remain unchanged.
