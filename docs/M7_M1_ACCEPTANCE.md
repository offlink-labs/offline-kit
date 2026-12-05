# M7 — Target-M1 acceptance complete

Recorded 2026-11-14 (America/New_York). Target: MacBook Air (M1, 2020),
Apple M1, 8 GB, user-reported macOS Golden Gate 27.2.

**Status: M7 acceptance complete as of 2026-11-14, with the measured memory
caveat below.** Implementation merged in private PR #25 (`4ac1382`). The capture
helper, launcher correction and this evidence/status follow-up are tracked in
PR #26, which retains the
final tested head, hosted CI and merge outcome. No release/tag is claimed.

## Earlier functional evidence

The user performed the guided checks on the M1 and reported the results in chat.
On reconnection to the development Mac, the user confirmed: “All tests passed.
I do not have metadata on the results.” These are **user-reported functional
passes**, not an automated hardware benchmark. No private prompts, history,
account files, serial numbers or backup manifests are included.

| Check | Recorded result |
| --- | --- |
| Compatible staged Command Line Tools; Git and Make | Passed; earlier missing developer-directory blocker resolved |
| Staged provisioning inventory | All 13 artifacts verified |
| Fresh Python environment from staged assets | Offline rebuild passed; networking stayed disconnected |
| Frontend rebuild from staged assets | Passed; all 10 output files matched; networking stayed disconnected |
| Rebuilt app Search and preview | Passed against the synthetic rehearsal document |
| Grounded Chat | HTTP 200, expected synthetic answer, local citation; browser retest passed |
| Unsupported question and subsequent supported Chat | Passed |
| Localhost-only requests; Chat/history privacy headers | Passed; both endpoints reported `Cache-Control: no-store` |
| Memory pressure and usability | Stayed green during Chat; no crashes or slowdowns reported |
| Normal physical SSD eject/reconnect | Passed after closing Terminal; all three before/after checksums reported OK |
| Post-remount catalog verification, Search, saved history and new cited Chat | Passed in the user's final confirmation |
| Actual second macOS account | Source/manifest readable, synthetic workspace writable; per-account Ollama installation passed |
| Fresh second-account Python environment and offline startup | Passed |
| Second-account cited Chat, shutdown and restart without reinstalling | Passed; networking remained disconnected |

The initial eject attempt correctly refused while Terminal/login held the SSD.
The user closed Terminal and used normal ejection; no forced unmount or deliberate
power loss was performed. The three checked files were the synthetic source,
fixture catalog and fixture conversation database. Their hash strings were not
supplied. Earlier M6 temporary-root loss/restoration checks remain separate from
this normal physical-remount check.

Chat initially reported no matching content despite an indexed fixture. The
subsequent adapter diagnostic found one eligible matching passage; the HTTP
request returned 200 with the expected answer and citation, and browser Chat
then worked. The original transient cause was not established and no retrieval
code fix is claimed. The citation's unknown source-verification date is expected
for this synthetic document. This small fixture does not measure large-library
performance or general answer quality.

## Quantitative M1 review — 2026-11-14

The user supplied the successful automated capture from the 8 GB Apple M1,
macOS 27.2 and Safari 27.2, recorded at 13:24 EST. The
[original report and review](evidence/m7-m1-acceptance/README.md) are saved.
All 42 input hashes match the SSD files. All five HTTP requests returned 200,
passed the expected source/answer/citation checks, and retained `no-store`.
Both owned services stopped with zero cleanup errors. The launcher correction
(removing its unnecessary HTTPX dependency) is present and included in the hash match.

| Measurement | Observed value |
| --- | --- |
| Search request | 15 ms |
| First observed Chat request / rendered answer | 1.075 s / 1.089 s |
| Warm Chat 1 request / rendered answer | 109 ms / 160 ms |
| Warm Chat 2 request / rendered answer | 105 ms / 159 ms |
| Warm Chat 3 request / rendered answer | 150 ms / 159 ms |
| Warm Chat request median | 109 ms |
| Memory samples | 15 over 14.091 s; target one-second interval |
| Sampling errors / missing footprint counters | 0 / 0 |
| System swap before / after / maximum | 108.75 / 737.88 / 745.88 MiB |
| System swap increase | 629.13 MiB |
| Kernel memory pressure | 8 normal samples (1), then 7 warning samples (2); no critical samples (4) |

| Process group | Sampled peak RSS | Sampled peak physical footprint |
| --- | ---: | ---: |
| UI Python | 62.61 MiB | 53.34 MiB |
| Ollama and model runner | 937.22 MiB | 142.14 MiB |
| Safari and shared WebKit | 273.80 MiB | 1,344.40 MiB |

**Memory caveat:** unlike the earlier manual green-pressure observation, this
measured run reached warning pressure at 8.060 s and ended at warning at 14.098 s.
Do not describe it as green throughout or claim that pressure subsequently
recovered. Swap grew while requests still completed successfully and quickly;
the user reported a successful run. This does not establish the cause of memory
pressure or attribute all swap growth to OFFLINE-KIT. Safari/shared WebKit includes
other tabs/services and accounted for about 1.2 GiB footprint even before capture
opened its test tab. Other running applications were not inventoried.

**Acceptance decision:** the missing quantitative evidence is now supplied and
reviewed. Under the existing [target gate](TARGET_M1_ACCEPTANCE.md), failure means
a killed model/browser, sustained critical pressure, or swapping severe enough
to make the workflow unusable. None is recorded in this completed run; all requests
and cleanup passed. Together with prior offline reconstruction, backup/restore,
second-account, recovery and release checks, this closes M7 acceptance for the
tested small synthetic workload, with the warning/swap observation retained.
No new numeric pass threshold was chosen after seeing the results.

These are one-second sampled group maxima, not absolute peaks. RSS and physical
footprint measure different things; do not sum the columns or treat group totals
as complete unified-memory use. Shared allocations can be counted more than once.
Fetch timing includes the helper's body/JSON inspection; rendered timing includes
50 ms UI polling. The first request is not a certified cold-start benchmark.
Physical network disconnection is operator-confirmed. Historical CLI transcripts
and exact installed Git/Make versions were not retroactively reconstructed.
No large-library, extended-session or post-run pressure-recovery guarantee is made.

The [capture procedure](M7_MEASUREMENTS.md) remains available for future regression
comparisons. Another M1 run is not required to close this recorded acceptance.

## Development-side final review

The final review checked the developer-tools follow-up against the earlier
release/security review: readiness is tested before online setup, installer
recommendations remain hash/OS/profile bound, and the helper prints native
signature checks without installing software. No new blocking code issue was
found. Historical source/archive, mount and rollback fixes retain their existing
regression coverage. Final local and hosted checks are linked from
[M7 hosted CI](M7_HOSTED_CI.md) and the
[final evidence](evidence/m7-final/README.md).

The measurement/acceptance follow-up passed **304 local regression tests with
zero skips** under OS network denial, including the launcher's missing-HTTPX
regression. Release/license, shell syntax and read-only planning checks also
passed; see [local validation](evidence/m7-m1-acceptance/local-validation.json).
Subsequent hosted checks also passed: macOS 304 tests, Linux 301 passed with
three expected platform skips, plus frontend, advisories and rollback. See
[M7 hosted CI](M7_HOSTED_CI.md) and PR #26 for final-head results.
