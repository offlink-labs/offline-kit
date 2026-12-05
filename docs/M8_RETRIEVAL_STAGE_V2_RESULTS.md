# M8 retrieval-stage diagnostic v2 — 2026-11-15

## Outcome

The user accepted all 12 frozen targets before any model run. In the final
diagnostic-only follow-up, the `gemma3:1b` rewrite produced valid single-token
queries for all eight answerable cases. Retrieval still supported **0/8**
answerable targets. Seven rewrites returned no candidates; one found a passage
with five original-question anchors but not the approved expected passage.
All four unsupported controls were blocked before a rewrite request.

The first follow-up also exposed two diagnostic issues: its prompt allowed
multiword phrases that its validator rejected, and it re-filtered rewritten
candidates with the entire original question before scoring. The diagnostic
runner was corrected to request 2–4 single-word terms and select candidate
context using those terms, then score passage support and original anchors.
These changes are limited to the diagnostic tool; production retrieval code
and settings are unchanged. The corrected runner tests pass 10/10.

The model was already present in the SSD store, so no download occurred. A
temporary Ollama server bound only to `127.0.0.1:11435`, with cloud disabled,
read that store and was stopped after the run. Only synthetic questions were
sent; no source text was sent. The private report is at
`runtime/m8-retrieval-diagnostic-approved/runtime/m8-retrieval-diagnostic-zl_qw2z4/report.json`.
Aggregate evidence is in
[JSON](evidence/m8/retrieval-stage-v2-results.json).

This is a **failed diagnostic candidate**, not an M8 pass. Do not integrate a
retrieval change based on these reviewed cases alone or count them as blind
acceptance. The next step is a separately scoped retrieval investigation and
new untouched acceptance holdout; the broader M8 90% retrieval gate remains
open.
