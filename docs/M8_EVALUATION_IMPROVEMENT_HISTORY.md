# M8 evaluation and improvement history

This page collects product fixes and evaluation results so retrieval evidence,
answer quality, and M1 acceptance are not conflated. Diagnostic rankers remain
separate from production retrieval unless explicitly stated below.

## Product fixes already recorded

- The M8 source-grounded answer follow-up corrected four named answer failures,
  improved citation and source-scope handling, and preserved the five intended
  refusals. A separate four-case diagnostic passed. See
  [source-grounded results](M8_SOURCE_GROUNDED_RESULTS.md).
- Book metadata answers were changed to use the labeled author field instead
  of inferencing from a Gutenberg identifier. Emergency checklist answers now
  retain the governing “Recommended Items” heading and its optionality. See
  [the accepted answer review](M8_HUMAN_REVIEW.md) and
  [M8 acceptance](M8_ACCEPTANCE.md).
- The current 24-case answer candidate was accepted by the user for its named
  report; that approval is tied to that candidate and does not transfer to new
  answers, retrieval algorithms, or the M1 trial.

## Retrieval methods evaluated

| Method | Result | Decision |
| --- | --- | --- |
| Phrase-transfer retrieval | 6/8 on two fresh repeats; same as tokenwise BM25 | Rejected; exposed set cannot be tuned. See [v6 results](M8_TOKENWISE_PHRASE_TRANSFER_V6_RESULTS.md). |
| Distinct-term coverage reranking | 6/8 on two repeats; no improvement over tokenwise BM25 | Rejected. See [plan/results](M8_TERM_COVERAGE_RERANK_V1_PLAN.md). |
| Original-query plus local rewrite-term RRF | 6/8 hybrid on both runs; rewrite-only FTS 0/8 then 1/8 | Rejected. Controls were blocked before rewrite; no source text was sent. See [run results](M8_ORIGINAL_REWRITE_FUSION_V1_PLAN.md). |
| Corpus-IDF-weighted tokenwise BM25 RRF | 8/8 on Python v1 and 8/8 on fresh cross-document v2, both with zero control false supports; equal-weight RRF scored 6/8 and 7/8 | Promising retrieval-only result, but unintegrated. See [v1 results](M8_IDF_WEIGHTED_RRF_V1_RESULTS.md) and [v2 results](M8_IDF_WEIGHTED_RRF_V2_RESULTS.md). |
| Weighted-RRF end-to-end answers, first holdout | Exact supporting contexts improved from 1/8 (strict FTS) to 5/8, but correct-and-cited answers were 0/8 and 3/8 respectively; controls were 4/4 and 2/4 | Answer-quality gate failed. Do not integrate or tune on this exposed set. See [answer results](M8_ANSWER_QUALITY_IDF_RRF_V1_RESULTS.md). |

Earlier vector-fusion diagnostics also passed a narrow 8/8 set but scored 7/8
on a fresh broader set, while lexical tokenwise BM25 scored 6/8 on its first
12-case diagnostic. These results remain diagnostic and do not justify a
production change; see [vector-fusion results](M8_TOKENWISE_VECTOR_FUSION_PLAN.md)
and [tokenwise results](M8_TOKENWISE_HYBRID_RESULTS.md).

## Evaluation-process improvements

- Retrieval candidates now use separate, machine-readable holdouts frozen
  before probes, with source and catalog hashes, exact target checks, query-term
  overlap checks, and duplicate-target audits.
- Baselines and candidate lanes are reported separately. Retrieval support is
  not counted as generated-answer correctness; related-source hits are not
  treated as support.
- Raw outputs remain in permission-restricted, ignored runtime directories.
  Local model diagnostics use a separate cloud-disabled loopback service at
  `127.0.0.1:11435`; the configured application listener at `11434` is left
  untouched.
- Every diagnostic records its limitations and whether review was performed
  by the user or by the assistant at the user's request. Assistant review is
  not described as independent human review.

## Current gate

The second evidence-use and abstention set has now been run twice with the
prompt, model, and both retrieval lanes unchanged. Weighted RRF scored 7/8
positive answers but only 2/4 controls, and regressed on a question strict FTS
answered correctly. The answer-quality gate failed; do not integrate or tune
on this exposed set. See [v2 results](M8_ANSWER_QUALITY_IDF_RRF_V2_RESULTS.md).

A fresh v3 set then evaluated one targeted synthesis-prompt candidate. The
candidate scored 4/8 positive answers and 2/4 controls on both repeats; strict
FTS scored 0/8 positives and 3/4 then 2/4 controls. The candidate continued to
misread examples, hallucinate unsupported details, leak prompt wrappers, and
produce malformed answers. It was rejected and the production prompt restored
unchanged. This set did not exercise positive-answer no-regression because
strict FTS retrieved none of the positive anchors. See [v3 results](M8_ANSWER_QUALITY_IDF_RRF_V3_RESULTS.md).

The v4 experiment tested paragraph-expanded weighted-RRF context on a Python
match-pattern set that had previously been used for retrieval-only evaluation
(no answer generation), so it was not a fully fresh retrieval holdout. It scored 2/8 positives and 1/4 controls, then
3/8 positives and 2/4 controls. The evaluation-only selector used approximate
chunk offsets and LF-only paragraph boundaries, mapping some hits to unrelated
text (including a novel quotation for a Python query). It was rejected; no
production retrieval code changed. See [v4 results](M8_ANSWER_QUALITY_IDF_RRF_V4_RESULTS.md).

The v5 candidate then corrected v4's offset and CRLF defects on a fresh
front-matter holdout, but answer quality still failed: weighted RRF scored 3/8
positives and 2/4 controls, then 5/8 and 2/4. It also invented page and print
counts and selected nearby facts. No production retrieval code changed. See
[v5 results](M8_ANSWER_QUALITY_IDF_RRF_V5_RESULTS.md).

M8 answer quality still fails. Weighted RRF remains unintegrated, and M8
acceptance and the seven-day M1 trial remain open.

After v11, the evaluation-only validator was changed to compare numeric
quantities with nearby units, normalize common number words, and ignore page
labels and ordered-list markers. The paragraph selector now requires a fused
chunk to match at least two distinct query terms and preserves extracted PDF
page labels in citations. These are implementation changes only: no model or
retrieval probe has run, v11 remains retired, and a fresh accepted holdout is
required before assessing them. Details and limits are in the [v11 follow-up
note](M8_V11_FOLLOWUP.md).

A fresh v12 holdout was frozen from an official NWS page acquired under a
bounded 2 MB authorization. The user accepted its exact hash and approved two
local repeats. Weighted RRF supplied supporting context for 8/8 positives, but
correct-and-cited answers scored 6/8 and 7/8, with no clear declines for any of
the four unsupported-detail controls in either repeat. The paired validator
rejected no answers; the candidate failed and the exposed set is retired. See
the [v12 results](M8_ANSWER_QUALITY_V12_RESULTS.md) and [answer
review](evidence/m8/answer-quality-v12-answer-review.json).

The initial readiness audit found no unexposed source in the 10-document frozen
catalog. A separate local project guide was then designated and evaluated in an
isolated catalog, as recorded in the [v6 readiness audit](M8_ANSWER_VALIDATOR_V6_READINESS.md)
and [v6 results](M8_ANSWER_VALIDATOR_V6_RESULTS.md).

A separate v6 diagnostic used the local Command Line Tools guide. Weighted RRF
scored 4/8 then 3/8 positives and 4/4 controls in both repeats; strict FTS scored
5/8 then 6/8 positives. Paired validator post-processing rejected nothing and
did not change the weighted-RRF scores. A question was revised after the
prototype changed but before any query or model probe, so this is diagnostic,
not promotion-quality evidence. No production code changed. See [v6
results](M8_ANSWER_VALIDATOR_V6_RESULTS.md).

The accepted v7 mobile-guide holdout then scored 4/8 weighted-RRF positives and
4/4 controls in both repeats. The output validator rejected nothing, and the
candidate remains unpromoted. After that holdout was exposed, AV7-07 was
clarified to state that the large movie should be one the user already owns.
Supplemental repeats on the revised file scored 4/8 and 5/8 positives; they are
diagnostic only because the remaining questions were already exposed. Both
versions are retired from tuning. See [v7 results](M8_ANSWER_VALIDATOR_V7_RESULTS.md).

A new v8 target set used the previously unqueried National Archives
Constitution transcription. Its eight anchors are exact, but a corrected audit
found only 5/8 positive anchors had two query terms in the same 200-character
chunk; AV8-05 also needs to specify the original constitutional text. The
catalog and both model runs predate the acceptance record, so the runs are
pre-acceptance diagnostics, not approved repeats. The exposed set is retired.
See the [v8 exposure review](evidence/m8/answer-quality-v8-exposure-review.json)
and [diagnostic results](M8_ANSWER_QUALITY_V8_RESULTS.md).

The accepted v10 Emancipation Proclamation holdout then scored 6/8 and 7/8
correct-and-cited positives, with 1/4 and 2/4 clear declines on numeric
controls. Paired validation replaced fabricated vessel counts with generic
refusals, which remain below the required explicit-decline standard. The
7/8-plus-4/4 gate failed, so weighted RRF and the validator remain
unintegrated; this exposed set is retired from tuning. See [v10 results](M8_ANSWER_QUALITY_V10_RESULTS.md)
and the [manual review](evidence/m8/answer-quality-v10-answer-review.json).

V18 was rejected after the two accepted repeats scored 7/8 and 6/8 for
correct-and-cited positives. It declined all four numeric controls and
preserved the tested negative relations, but falsely refused a qualitative
depth question and gave an incomplete movement answer in one repeat. The
exposed source and holdout are retired; see [v18 results](M8_ANSWER_QUALITY_V18_RESULTS.md).

The post-v18 evaluator-only correction removes generic “what depth” phrasing
from the numeric-extent trigger while retaining explicit extent requests,
units, and count nouns. This addresses the demonstrated false refusal without
changing production behavior. The [v19 plan](M8_ANSWER_QUALITY_V19_PLAN.md)
records the fresh-source evaluation. Its bounded NASA capture and source audit
are complete, and the 12-case holdout is frozen at SHA-256
`e9822da6f772e5b4c7edbac1e1ad95b5796e489910b63ff92dd438938c7e1782`. It is
accepted; the isolated catalog was created and exactly two authorized repeats
completed. Weighted RRF scored 6/8 correct positives in both runs, declined
all four unsupported numeric controls, and regressed on a positive answered
by strict FTS. The candidate was rejected and the holdout retired. See the
[v19 results](M8_ANSWER_QUALITY_V19_RESULTS.md) and
[manual review](evidence/m8/answer-quality-v19-answer-review.json).

The seven-day M1 trial remains an independent open gate. It requires seven
distinct days of real use on the target MacBook Air M1 under the disconnected
operating conditions in [M8_TRIAL.md](M8_TRIAL.md); M5 runs cannot substitute.

After v19, the evaluation-only query-scope parser was changed to stop a fronted
prepositional scope at commas, semicolons, or colons before a following question
clause. The accepted v20 holdout then retrieved relevant facts for all four
comma-scoped positives, but weighted RRF answered only three correctly; overall
it scored 4/8 and 5/8 supported positives, below the 7/8 gate. It declined all
four unsupported numeric controls in both repeats, but regressed on strict FTS
positives. The candidate was rejected and the exposed holdout retired. See the
[v20 results](M8_ANSWER_QUALITY_V20_RESULTS.md) and [answer review](evidence/m8/answer-quality-v20-answer-review.json).

The next answer-quality evaluation needs a fresh, unexposed source and holdout;
focus on supported-answer refusals and unit matching. The separate seven-day M1
trial remains open and must run on the target device.


The accepted v22 USGS water-facts holdout then scored 2/8 correct supported
positives in both repeats, below the 7/8 gate. Weighted RRF clearly declined
all four unsupported quantity controls; strict FTS retrieved no positive
answers, so no per-case regressions were observed. The four scoped targets
scored 0/4, and neither unit repair nor strict-FTS fallback was exercised. The
candidate was rejected and the exposed holdout retired. See [v22 results](M8_ANSWER_QUALITY_V22_RESULTS.md) and [manual review](evidence/m8/answer-quality-v22-answer-review.json).

The subsequent v21 USGS *Steps to the Moon* holdout scored 4/8 weighted-RRF
positives in both repeats and declined all four unsupported controls. Strict
FTS also scored 4/8; weighted RRF regressed on three cases that strict FTS
answered correctly. Only one of four comma-scoped positives was answered
correctly. The candidate failed the positive, no-regression, and scope gates
and is rejected; the exposed set is retired from tuning. See [v21 results](M8_ANSWER_QUALITY_V21_RESULTS.md) and [manual review](evidence/m8/answer-quality-v21-answer-review.json). The M1 trial remains open.

The accepted v23 USGS volcano holdout scored 6/8 weighted-RRF positives in each
repeat, below the 7/8 gate. It declined all four unsupported numeric controls;
strict FTS scored 2/8, with no per-case regression. The paired validator did
not catch a nonresponsive answer on the thin-magma eruption question. Unit
repair and strict-FTS fallback were not exercised. Reject the candidate and
retire the exposed holdout from tuning. See [v23 results](M8_ANSWER_QUALITY_V23_RESULTS.md) and [manual review](evidence/m8/answer-quality-v23-answer-review.json). The seven-day M1 trial remains open.

After bounded-source approval, a fresh v24 holdout was prepared from selected
NWS radar text. Its evaluation-only candidate adds a scoped event-outcome guard
for the v23 wrong-relation failure. After exact-hash acceptance, two local
repeats scored 5/8 positive expected points and 4/4 numeric-control declines
each. The candidate failed; the validator missed radial-velocity coverage,
negative-phase polarity, and completion-condition matching. The radar holdout
does not exercise the magma-specific guard. Retire the exposed set; another
fresh source and holdout are required. See [v24 results](M8_ANSWER_QUALITY_V24_RESULTS.md), [case review](evidence/m8/answer-quality-v24-answer-review.json), and [source provenance](evidence/m8/nws-radar-how-it-works-v24-provenance.json).

The next evaluation-only candidate adds validator constraints for both radial
directions, positive/negative phase polarity, and scan-completion conditions.
These changes remain unprobed; v24 is retired and must not be reused to tune or
score them. Source acquisition and exact-hash holdout acceptance are still
required before any new retrieval or model probe.

The accepted v25 USGS landslide holdout completed exactly two authorized
repeats. Weighted RRF scored 3/8 supported positives in each run and declined
all four unsupported numeric controls; strict FTS scored 0/8. The candidate
failed because it refused three supported targets, misclassified the supported
five-mode list as an unsupported quantity, and did not answer the requested
term “submarine.” It correctly handled the gravity/strength relation and
tsunami outcome. Reject the candidate and retire v25; another attempt requires
a revised evaluation-only candidate and a newly approved unexposed source. See
[v25 results](M8_ANSWER_QUALITY_V25_RESULTS.md) and [case review](evidence/m8/answer-quality-v25-answer-review.json).
The seven-day target-M1 trial remains open.

The exact-hash-approved v31 NASA Space Place Space Weather holdout completed
two paired local runs. The validated candidate selection scored 6/8 supported
answers and refused 4/4 unsupported numeric controls in both runs, below the
7/8 positive threshold. It returned an incomplete solar-wind definition and
refused a supported multi-step particle path in both runs. Strict-FTS fallback
recovered one additional supported answer without per-case regression, but the
positive gate still failed. Retire v31 from tuning. Add general synthetic
coverage for definitions assembled across adjacent sentences and multi-step
process answers before freezing a new candidate and seeking approval for a fresh
source-backed holdout. See [v31 results](M8_ANSWER_QUALITY_V31_RESULTS.md) and
[answer review](evidence/m8/answer-quality-v31-answer-review.json).

The exact-hash-approved v32 NASA Space Place eclipse holdout then completed two
paired local runs. The candidate scored 4/8 and 5/8 supported answers and
declined all 4/4 unsupported numeric controls in both. It failed both the 7/8
positive threshold and no-regression gate: weighted retrieval refused a
strict-FTS-supported lunar-eclipse answer in both runs. It also refused the
supported viewing-position question and did not give the orbital-tilt reason
for the monthly-eclipse question. V32 is retired from tuning. Although the
general antecedent/process changes passed synthetic fixtures and the full
531-test suite, real-answer quality remains unresolved. See [v32 results](M8_ANSWER_QUALITY_V32_RESULTS.md)
and [answer review](evidence/m8/answer-quality-v32-answer-review.json).
