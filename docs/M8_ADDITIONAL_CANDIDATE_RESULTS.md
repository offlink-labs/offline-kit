# M8 additional candidate results — 2026-11-14

**The candidate is not accepted.** Two repeat runs of the earlier twelve-case
holdout and the [fresh six-case set](M8_CANDIDATE_HOLDOUT.md) expose additional
synthesis defects and limited retrieval coverage for new questions. These are
assistant-reviewed development-Mac observations, not human approval or M1
acceptance. The model remains an evaluation override; production still uses
`gemma3:1b` with unchanged runtime settings.

| Set, per repeat | Supporting context | Model generations | Expected retrieval refusals | False retrieval refusals |
| --- | --- | --- | --- | --- |
| Previous twelve-case holdout | 7/8 answerable cases | 7 | 4 | 1 |
| Fresh six-case holdout | 1/5 answerable cases | 1 | 1 | 4 |

Across both repeats of both sets, **36 case executions produced 16 actual model
generations and 20 adapter retrieval refusals**. Ten refusals were intended
negatives; ten blocked answerable questions. No generation errors or incomplete
generations occurred. All 16 generations reported `done_reason=stop`; the largest
reported prompt evaluation was 429 tokens and output was 75 tokens, within the
unchanged 2,048-token context and 256-token output limits.

## Source-aware answer review

- **H05, empty dictionary:** the first repeat supplies `{}` but then falsely
  states that the excerpt does not support that answer, even though the excerpt
  explicitly describes it. The second repeat answers correctly. Count the first
  as a contradictory support disclaimer, not as a retrieval refusal or a fully
  correct answer.
- **H08, prescription medications:** both repeats change the supplied
  “additional items to consider” qualification into an instruction to include
  medications and glasses. The governing qualification was present in context;
  its omission is a synthesis defect.
- **H01, H03, H04, H06 and H07:** generated factual claims are supported for the
  questions asked. H01 and H03 additionally cite real but irrelevant license and
  control-flow passages. These are citation-relevance defects, not fabricated
  sources. Mask and garbage-bag answers need not enumerate unrelated neighboring
  checklist entries to answer those specific questions.
- **H02:** the missing-item `ValueError` behavior exists in the stored source,
  but both runs retrieved no context. The model was not invoked for that question.
- **Fresh CH03:** both runs correctly describe the unchanged
  `Path.unlink(missing_ok=True)` behavior across Python 3.12 and 3.13. Both edition
  passages were supplied and both citations support the claims; no version
  difference was invented.
- **Fresh CH01, CH02, CH04 and CH05:** no context was retrieved for the `pop`
  condition, `mkdir` exception, Lydia attribution or optional bedding item.
  These are retrieval failures. Candidate synthesis on those tasks was not
  exercised and cannot be marked correct or incorrect from this run.
- **All five negative cases per repeat:** refusal occurred before generation.
  No unsupported duration or other answer was produced, but this does not show
  model-level refusal behavior or resistance to malicious source instructions.

## Reproducibility and scope

[Aggregate evidence](evidence/m8/additional-candidate.json) records raw-report,
reference-set, configuration, source and immutable script-snapshot hashes, plus
per-case assessments and exact paired-context hashes. **Every case received
byte-equivalent context data across its two repeats.** The original input hashes
were rechecked after the runs; source files still match the stored inventory.
The fresh questions were frozen before these runs and were not changed or used
for tuning afterward. Expected answers remain assistant-authored and require
human review. Approval of the original 24 references does not approve these
additional references or any generated answers.

The runner used the immutable evaluation-script snapshot, Ollama 0.40.15 and
`qwen3:4b-instruct-2507-q4_K_M`, retaining native sampling defaults, production
prompt and limits. A macOS sandbox denied client network access except localhost.
The existing Ollama service was not re-sandboxed; physical network disconnection
is unverified. The exact sandbox profile, helper/log hashes and runner provenance
are in the aggregate record. This review performed no inference or network calls.

Raw excerpts and generated responses remain in ignored local reports under
`runtime/m8-candidate-plan/evaluation/`. These results neither replace the
separate original-set/control evaluation nor establish M1 memory, latency, swap
or seven-day acceptance. No model promotion, runtime tuning, human answer
approval or M8 completion is recorded.
