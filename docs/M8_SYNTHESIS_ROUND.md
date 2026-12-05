# M8 synthesis correction and model comparison — 2026-11-14

**The implementation and comparison round is complete; synthesis acceptance
still fails.** Demonstrated PDF continuation/qualification defects are fixed,
and attribution excerpts retain more surrounding dialogue. The default model,
production prompt, generation limits, keepalive and retention are unchanged.
Neither tested prompt variant nor the staged 3B model demonstrated sufficient
reliability to recommend a default change.

## Implemented changes

- Keep lowercase wrapped PDF continuations with their item, including when the
  query matches the continuation. Blank lines, bullets and page boundaries stop
  continuation. Refuse an oversized item instead of returning a cut instruction.
- Preserve the governing PDF heading, including optional “items to consider”
  qualifications, without adding intervening unrelated list entries.
- Preserve up to two preceding paragraphs for attribution questions within the
  existing budget. Text remains verbatim; no inferred speaker labels are inserted.
- Add an explicit evaluation-only `--model` argument and record the actual model
  separately from the unchanged configuration hash. It does not download models
  or alter the default.

The PDF fix addresses the observed plain-text layout. It does not establish
correct grouping for arbitrary columns, uppercase continuations or scanned PDFs.
All original files and catalogs were preserved by this slice. Generated answers
can still omit qualifications even when the complete text is supplied.

## Experiments and decisions

[Ten synthetic controls](evidence/m8/synthesis-controls.json) were frozen before
implementation: method use, explicit/ambiguous speakers, complete/missing editions,
wrapped items, unsupported conditions, an instruction embedded in a source, and
unknown currentness. Expected answers are assistant-prepared; human review is pending.

| Experiment | Scope | Result / decision |
| --- | --- | --- |
| Existing prompt, gemma3:1b | Two frozen-set and two control runs | False refusals, incorrect attribution and incomplete version comparisons persist. Keep as the existing baseline, not accepted quality. |
| Task-specific prompt, gemma3:1b | Same questions and repetitions | Fixes the copy question but introduces wrong names/counts, invented edition behavior and two incomplete generations. Rejected. |
| Existing and task-specific prompts, staged qwen2.5-coder:3b | Two frozen-set and two control runs per prompt | Some API answers improve; attribution, edition consistency, unsupported details and source-instruction handling fail. No default switch. |
| Separate system instructions plus structured source data | Ten controls, two repeats, both models: 40 requests | Both guess ambiguous speakers; Qwen follows the embedded instruction in one repeat. Rejected as a safeguard. |

Both models were already staged and available locally; no model was downloaded
by this task. The comparison used the same 2,048-token context and 256-token
output limits. Model-native sampling defaults were preserved and recorded, so
this is a package comparison rather than an experiment holding every sampling
parameter equal. The separate system-field experiment used Ollama's documented
[generate API](https://docs.ollama.com/api/generate); that API change was not
adopted in production.

The same retrieved contexts were verified across all eight frozen comparison
runs. Inference clients were OS-restricted to localhost. Physical network
disconnection is not claimed. The pre-existing Ollama service was left running;
this task did not start or stop it. These are development-M5 observations, not
M1 memory, latency or acceptance results.

## Final isolated results

Concurrent [concept-retrieval work](M8_CONCEPT_RETRIEVAL.md) appeared in the shared
checkout during this work. It was preserved. On-disk hashes recorded by long-running
comparison processes cannot prove which module bytes were already loaded; the
raw reports retain that caveat. Retrieved-context equality was independently checked.

For final verification, a disposable checkout of `b92941c` received only this
synthesis slice. Its code identity stayed fixed during tests and evaluations.
The shared checkout requires separate combined validation; this record does not
certify the concurrent lexical edits or replace their separate 19/19 result.

Each of two isolated default-model runs produced **18/19 supporting-context
checks**, 18 completed responses and six retrieval refusals. All five intended
refusals were preserved. False refusals remain for M8-09 in both runs and M8-05
in one; M8-11 misattributes speech in both; M8-18 omits requested edition changes
in both. The pet answer preserves the optional-item qualification in both runs.

Each additional-set run produced 7/8 supporting-anchor checks and preserved four
intended refusals. The empty-dictionary false refusal remains. Full wrapped PDF
evidence is now supplied, but one dust-mask answer still ends its description
after “plastic”; medication answers omit the optional qualification. These
failures remain visible rather than being converted into a passing score.

The isolated OS-network-denied regression suite passed **351 tests**, zero failures,
errors or skips, in 25.548 seconds. Shell syntax, read-only plans and the release/
license guard passed. See [synthesis validation](evidence/m8/synthesis-validation.json)
and [aggregate evidence](evidence/m8/synthesis-round.json). Raw source excerpts,
prompts and model answers remain in the ignored local investigation directory.
No commit, push or publication was performed in this round.

## Remaining decision and M8 gates

The two staged models have not met the synthesis contract under the tested
conditions. Additional prompt tweaks are not established safeguards, and the
same-model verifier was already rejected in the earlier investigation. A further
model evaluation needs a separately selected candidate and a bounded acquisition
plan if it is not staged. There is no accepted replacement to promote or benchmark
on the M1 from this round.

M8 remains open for grounded-answer correctness and human source review, followed
by combined hosted CI and seven actual M1 daily-use sessions. Any future candidate
that passes source-aware review still needs M1 response-time, peak-memory, pressure
and swap measurements before a default change. No M5 measurement substitutes for
those hardware checks.
