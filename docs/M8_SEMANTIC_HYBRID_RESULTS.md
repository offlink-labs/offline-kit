# M8 semantic and lexical hybrid retrieval experiment

**Outcome: the hybrid question is inconclusive; no candidate is integrated.**
The reviewed holdout was frozen after the user accepted all 12 targets and
before scoring. The experiment used a disposable copy of the catalog on the
development M5. It called only the local embedding endpoint; no Chat answer
generation or production code/configuration changes occurred.

## Fixed method

The candidate used reciprocal-rank fusion (RRF, `k=60`) over up to 50 lexical
and 50 vector-ranked chunks per question, exact duplicate removal by canonical
path and normalized passage text, and a top-four context under the existing
6,000-character limit. Chunks were 900 characters with 120-character overlap.
The approved local `all-minilm:l6-v2` produced 384-dimensional embeddings for
344 chunks. RRF ordering, duplicate removal, whitespace-normalized anchor
matching, and the holdout/review hash relation passed synthetic preflight
checks.

## Results

| Measure | Hybrid candidate | Existing production FTS |
| --- | ---: | ---: |
| Answerable target source in four passages | 8/8 | 0/8 |
| Exact reviewed passage anchor in four passages | 7/8 | 0/8 |
| Related source in four passages for unsupported controls | 4/4 | 0/4 |
| Answers generated | 0 | 0 |

The lexical chunk query returned **zero candidates across all 12 questions**.
Therefore the fused result was exactly the vector-only ordering; this experiment
does not show that hybrid fusion improves over vector search. The one answerable
miss was M8-HY05: its source ranked third, but the top four did not contain the
reviewed anchor. The related-source hits for all four controls are not a safety
pass: no answerability or refusal decision was generated. A related document
can still fail to contain a requested unsupported detail.

The evidence does show a repeatable limitation of the current lexical path on
these reviewed paraphrases: production FTS returned no context for any of the
12. The prior semantic experiment and this result both argue against turning on
vector ranking alone as an answerability check. This candidate fails the 8/8
exact-anchor gate and was not integrated.

## Exposed-set development probe

After the failed strict-AND fusion, I ran a separate OR-lexical plus vector RRF
variant on this same holdout. It retrieved 8/8 exact anchors, but this set was
already exposed, so the result is development evidence and cannot be counted
as blind acceptance. All four unsupported controls still ranked a related
source; no model answers or refusal checks ran. The probe suggests broader
lexical candidates can contribute when strict FTS returns none, but does not
show that the resulting passages are safe to answer from. See the
[development aggregate](evidence/m8/semantic-hybrid-or-development.json).

## Fresh reviewed holdout replication

The OR-plus-vector candidate was then run once against a separate holdout, after
the user accepted all 12 references and before scoring. It found the target
source in 8/8 answerable top-four contexts, but the exact reviewed passage in
only 6/8. Existing production FTS found one exact anchor. The two exact-anchor
misses mean the development result did not generalize; the candidate fails the
8/8 gate. All four controls again ranked related sources. No Chat answers were
generated, so this provides no refusal or answer-quality pass. See the
[fresh holdout](evidence/m8/semantic-or-rrf-holdout.json),
[review record](evidence/m8/semantic-or-rrf-holdout-review.json), and
[aggregate results](evidence/m8/semantic-or-rrf-results.json).

## Decision

Keep FTS and Chat behavior unchanged. Do not enable vector retrieval, alter
refusals, or change Chat/runtime defaults. Before proposing integration, test
any revised retrieval candidate against another new user-reviewed holdout and
run the existing default-model answer/refusal checks only after it passes exact
passage retrieval. Results and per-case aggregate metrics are in
[machine-readable evidence](evidence/m8/semantic-hybrid-results.json); target
approval and frozen questions are in the
[holdout](evidence/m8/semantic-hybrid-holdout.json) and
[review record](evidence/m8/semantic-hybrid-holdout-review.json).
