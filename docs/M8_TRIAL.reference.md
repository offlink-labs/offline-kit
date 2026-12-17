# M8 trial sampling contract and historical status

The status below is the recorded M8 state, not a fresh hardware or quality decision.
Use [specialist checks](testing.md#record-an-m1-trial-day) for the current procedure.

**Not yet accepted.** The bounded v34 answer-quality gate passed, but broad retrieval
remains unresolved. The three existing private recorder reports are development
sessions on an Apple M5 dated 2026-11-14; none counts toward the target-M1 trial.
The current host is also an M5. Seven real disconnected days on the target M1
cannot be replaced by repeated synthetic runs or M5 measurements. The [question targets](M8_QUESTION_REVIEW.md) define the recorded workload.

## One daily recording

[Record and retain an M1 trial day](testing.md#record-an-m1-trial-day).

Sampling is every five seconds. RSS and physical-footprint peaks are sampled,
not absolute peaks; Safari/shared WebKit may include other applications. The
Ollama group includes all visible Ollama processes. Missing counters remain
explicit; process-inspection failures preserve system counters and mark the
report incomplete/error-bearing. An additional macOS sandbox can block `/bin/ps` even when system counters work. It sends no
network requests. The sampler does not attribute UI Python memory; the [M1 measurement helper](M7_MEASUREMENTS.md) supplies the separate synthetic full-process comparison. Group footprints are not additive total unified memory.
Physical network disconnection is an operator attestation, not independently
measured by this command.

## Repeat the real-source evaluation

[Run the maintained evaluation procedure](testing.md#repeat-source-grounded-evaluation).

## Maintenance checklist

[Maintain the trial and recovery checks](testing.md#maintain-the-trial-and-review-recovery).
The historical maintenance record required npm reassessment before **2026-12-13**
and preservation of the accepted v1.3.0 rollback baseline until newer bytes passed.
That deadline is not a current approval. [Recovery](RECOVERY.md) defines backup scope.
