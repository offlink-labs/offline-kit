# M1 measurement contract and evidence

[Run the maintained measurement procedure](testing.md#measure-m1-response-time-and-memory).

## Run on the M1

The procedure above owns setup, capture, interruption and report retention.

## What is measured

- Real packaged UI in Safari, with a measurement driver injected only into the
  disposable server's HTML. Production code and compiled assets are not edited.
- One Search for the synthetic rehearsal source and four Chat requests, each in
  a fresh conversation. Expected answer/citation and `no-store` are checked.
- Browser fetch-to-body/JSON duration for all five requests. Chat also records
  click-to-rendered-answer time, polled every 50 ms. The instrumentation adds a
  small amount of work; these are observed synthetic timings, not a throughput
  benchmark. The first Chat is labeled first observed; three follow promptly
  with the model retained, without asserting a certified cold start.
- Target one-second sampling of RSS and physical footprint for the owned UI
  process tree, owned Ollama/runner tree, and Safari/shared WebKit processes.
  The actual sample timestamps and unavailable-counter counts are included.
  Group peaks are maxima of simultaneous sampled sums, not sums of each
  process's individual peak. These are sampled maxima, not absolute peaks.
- System swap used and kernel memory-pressure level before, during and after.
  System totals include other apps; group footprints may double-count shared
  allocations and are not total unified-memory usage.
- Chip, RAM, macOS, Safari version and exact copied source/UI/config hashes.
  The default command refuses hardware other than Apple M1 with 8 GB RAM.

The browser group includes shared WebKit services that can belong to other apps.
Closing other tabs/apps improves attribution; the report deliberately does not
inspect tab titles, URLs, personal processes' arguments or conversation content.
Counter failures remain visible, rather than becoming zero usage. Physical
network disconnection is the operator's assertion via `--confirm-offline`, not
an inferred result of a failed external probe. The helper never probes the internet.

Darwin counters use the installed SDK's `rusage_info_v0`/`proc_pid_rusage` ABI
for RSS/physical footprint and `sysctl vm.swapusage`. Kernel pressure is retained
as the raw userspace level (normal=1, warning=2, critical=4); it is not a sampled
Activity Monitor graph color. See Apple's [pressure conversion implementation](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_memorystatus_notify.c).
The report leaves performance assessment to review; there is no invented latency
or swap cutoff. An existing nonzero swap value alone is not a failure.

## Isolation and retained files

The helper creates a private synthetic workspace on the SSD, copies only
code/UI/config and the verified Gemma components, and creates one synthetic
source/catalog. It uses the existing installed, signature-checked Ollama app
with a disposable HOME and model copy. Ollama must have its required port 11435
free; the UI uses 18019. It binds services to loopback, disables model cloud use,
removes proxy environment variables for child services, and forbids external
browser requests through the temporary page's CSP. No existing catalog, chat
history, settings, model store or user project is changed.

Only newly started service process groups are stopped. Safari is not quit and
other tabs are untouched. Model/catalog copies and synthetic logs are retained
for diagnosis; they use roughly the model's size (about 1 GB) per run. No automatic
recursive cleanup occurs. Reports contain numeric measurements, fixed check
outcomes and input hashes; no prompts, answers, cookies, tokens, process paths,
serial numbers or personal source content. Do not attach the whole workspace.

## Development validation

The real Safari/real Ollama run on the M5 captured all five successful requests,
correct citations and privacy headers, 14 memory samples with zero sampling or
physical-footprint errors, and clean owned-service shutdown. It is explicitly
marked `target_m1: false` and does not close M1 acceptance. Tests also exercise
report sanitization, missing/invalid observations, process-tree grouping, swap
parsing, same-origin/token controls and bounded result uploads.

The full suite passed **303 tests with zero skips**, including 16 new tests.
See [development evidence](evidence/m7-measurements/README.md) for the final source
hashes and results.

## Target-M1 capture reviewed — 2026-11-14

The actual M1/macOS 27.2/Safari 27.2 capture passed all five request checks and
recorded 15 memory samples without errors. The unnecessary HTTPX dependency in
the shell launcher's readiness probe was removed on the M1 before this run;
the helper itself never required that test-only package. The corrected launcher
is preserved and covered by a regression test using an environment without HTTPX.
Historical development hashes remain unchanged in their original evidence.

[The acceptance review](M7_M1_ACCEPTANCE.md#quantitative-m1-review--2026-11-14)
records exact timings, group peaks and the warning-pressure/swap caveat. M7
acceptance is complete for that scope; this does not claim a public release.

The follow-up suite passed **304 tests with zero skips**, including 17 measurement
checks and the missing-HTTPX launcher regression. See the
[target report and local validation](evidence/m7-m1-acceptance/README.md).
