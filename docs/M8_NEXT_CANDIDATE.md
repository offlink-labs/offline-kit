# Next M8 synthesis candidate

Status: user approved the bounded download and evaluation; acquisition completed.
All five layers passed SHA-256 verification; 2,497,293,803 bytes transferred,
within the 3,000,000,000-byte cap. Private acquisition evidence is retained at
`runtime/m8-candidate-plan/download-result.json`. Evaluation completed; candidate rejected for promotion (details below). Existing models are not
retested: [the prior round](M8_SYNTHESIS_ROUND.md) already rejected their tested
prompt variants. The default remains gemma3:1b and runtime settings stay fixed.

## Candidate and bounded acquisition

- Candidate: `qwen3:4b-instruct-2507-q4_K_M` (evaluation only).
- Official [Ollama package](https://ollama.com/library/qwen3:4b-instruct-2507-q4_K_M)
  and [publisher model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507).
  This is an instruction model candidate, not the previously tested coder model.
- Observed registry manifest SHA-256:
  `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`.
- Exact declared layer total: 2,497,293,803 bytes. Maximum approved proposal:
  3,000,000,000 transferred bytes; one model only, staged on the SSD. Verify
  registry layer SHA-256 values and preserve the Apache-2.0 license layer.
- No host software installation, default switch, context/output increase,
  concurrency change, idle change or retention change. If the staged runtime
  cannot load the package, report that failure rather than installing an upgrade.

The native template/sampling defaults differ between model packages; record them.
Keep the existing 2,048-token context and 256-token output limits. No M1 memory-fit
claim follows from the package size. The user explicitly approved this download and evaluation under the
AGENTS.md requirement for downloads over 100 MB.

## Reuse and acceptance

Use the current fixed retrieval implementation, the frozen 24 real questions,
and the ten existing synthesis controls. Run two repeats with the evaluation-only
model override. Reuse recorded baseline results rather than repeating rejected
experiments. Retain separate per-case retrieval, completion, claim-support,
attribution, qualification, edition and refusal findings. A model's self-review
cannot accept its own answers.

Only a candidate passing source-aware review advances to M1 measurement. Human
review remains required. The existing [trial procedure](M8_TRIAL.md) and
[measurement helper](M7_MEASUREMENTS.md) are reused; no duplicate trial tooling
is needed. Seven genuine M1 dates and user-observed device behavior cannot be
completed on the development M5 or simulated in one day. Do not change the normal
default without a separately reviewed M1 result and explicit authorization.

## Evaluation result — 2026-11-14

**Candidate rejected for promotion under the unchanged production limits.**
It loaded on the installed Ollama 0.40.15 without an upgrade. Two repeats of
24 frozen cases and ten existing direct-evidence controls completed. Both repeats
retained **19/19 supporting retrieval and 5/5 expected refusals**, with no request
errors or truncated generations. All ten synthetic controls passed agent source
review in each repeat; this is not human acceptance.

The candidate improved shallow-copy answers, speaker attribution, front-matter
location and the reserved-path edition comparison. It still failed material
reference targets in both repeats:

- M8-02 omitted Bingley's name, although the supplied dialogue contains it.
- M8-07 and M8-08 lost the checklist's additional-items-to-consider qualification;
  M8-13 also omitted the additional-items context required by its reference target.
- M8-19 correctly identified the parameter's addition in 3.13, then contradicted
  itself by concluding that the two editions do not differ for that parameter.

These failures rule out promotion; improvements and a fluent response do not
close the gate. This record covers the frozen set and existing direct controls. Supplemental
holdout work by the companion task is recorded separately. M1 performance runs
were not advanced after this frozen-set failure. Human reference-scope approval recorded by the companion
M8 task is distinct from accepting generated candidate answers.

[Sanitized evidence](evidence/m8/next-candidate.json) records every repeat,
per-case review, private report hashes, code/config/catalog identities, native
sampling parameters and template hash. Contexts exactly match the recorded
default-model baseline. Input hashes remained unchanged throughout. The client
was restricted to localhost by macOS sandbox; physical disconnection is not
claimed. Raw answers remain private on the SSD under
`runtime/m8-candidate-plan/evaluation/`. The production default remains
`gemma3:1b`; all runtime settings remain unchanged.

Acquisition provenance is shared with the companion task's
[candidate record](evidence/m8/candidate-acquisition.json) and
[research plan](M8_MODEL_CANDIDATE_PLAN.md); no duplicate download or baseline-model
comparison was performed. Existing M1 measurement/trial tools remain the eventual
hardware path once a candidate passes source-aware quality review.
