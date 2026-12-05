# M8 tokenwise BM25 plus vector-fusion holdout

Frozen 2026-11-15 before retrieval or model probes. Machine-readable cases:
[`tokenwise-vector-fusion-holdout.json`](evidence/m8/tokenwise-vector-fusion-holdout.json),
SHA-256 `106409c95bf1348f37b42fa51cbf573d69c263a98b73178e0b46324705c94161`.

The 12 cases cover eight source-backed questions about Python 3.12 list
stacks, queues, and list comprehensions, plus four unsupported capacity,
timing, memory, and maximum-depth controls. These source subsections were not
used in the earlier list deletion, sequence comparison, set, dictionary, or
match-statement holdouts. The Python tutorial archive is the already-staged
3.12.16 edition; direct source and index checks are in the
[source-check record](evidence/m8/tokenwise-vector-fusion-source-check.json).

The user passed M8-VF01 and asked the assistant to review the remaining targets.
All 12 references have now been source-checked; the review record distinguishes
the user's pass from the assistant's review of M8-VF02–VF12. No retrieval or
model call ran before review. See the
[review record](evidence/m8/tokenwise-vector-fusion-holdout-review.json).
The fusion method is fixed in
[M8_TOKENWISE_VECTOR_FUSION_PLAN.md](M8_TOKENWISE_VECTOR_FUSION_PLAN.md).
