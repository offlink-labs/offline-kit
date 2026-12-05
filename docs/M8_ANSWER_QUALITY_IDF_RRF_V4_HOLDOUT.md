# M8 answer-quality context v4 holdout

This fresh holdout was frozen before changing candidate context selection or
running retrieval/model evaluation. It contains eight Python 3.12 match-pattern
facts and four unsupported count, runtime, or nesting controls.

- [Machine-readable cases](evidence/m8/answer-quality-idf-rrf-v4-holdout.json)
- [Source and anchor checks](evidence/m8/answer-quality-idf-rrf-v4-source-check.json)
- [Source review](evidence/m8/answer-quality-idf-rrf-v4-reference-review.json)
- SHA-256: `b6c827b8f2a785aea9d92da3f7bb5ddfedfad61a2eaf94b825ba5861551bd6fc`

All eight positive anchors are exact substrings of the source, occur within a
200-character retrieval chunk, and overlap at least two query terms. The
positive targets do not duplicate the exposed answer-quality v1, v2, or v3
anchors. No retrieval or model probes ran before freeze.

## Fixed comparison

Compare strict FTS with the same IDF-weighted RRF ranking. The candidate changes
only context selection: rank existing 200-character chunks, then expand a
selected hit to its complete stored source paragraph; omit hits that cannot be
located or do not fit the 6000-character budget. Keep the `gemma3:1b` model,
existing answer prompt, 2048 context/256 output limits, four-passage limit, and
isolated cloud-disabled `127.0.0.1:11435` endpoint unchanged. Run two repeats
and review every answer, claim, citation, and refusal. Raw answers remain in
ignored runtime storage.

Acceptance requires at least 7/8 correct-and-cited positive answers, 4/4 clear
control declines in each repeat, no material hallucinations, and no regression
on any positive strict FTS supports. The candidate remains diagnostic and does
not modify production retrieval.


## Holdout reuse audit

A later audit found that these eight question/anchor pairs match the earlier
retrieval-only `M8-TW01`–`M8-TW08` set. That prior experiment generated no
answers, so the cases were unexposed for answer-generation scoring, but v4 was
not a fresh retrieval-query holdout. The original audit checked only the v1–v3
answer-quality sets. This limits v4 as fresh retrieval evidence; the v5 set is
checked against all prior frozen M8 holdouts.
