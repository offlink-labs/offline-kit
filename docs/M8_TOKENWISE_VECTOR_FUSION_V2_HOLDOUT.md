# M8 tokenwise vector fusion v2 holdout

Frozen on 2026-11-16 before retrieval or model probes. The machine-readable
holdout is [here](evidence/m8/tokenwise-vector-fusion-v2-holdout.json), SHA-256
`28a31b515b422933b1d3194da6d163ce339276f3a48fb7150c91dc3418a7514f`.

The 12 cases cover eight reference-backed facts about tuple syntax and
unpacking, dictionary indexing and construction, and loop ordering, followed
by four unsupported numeric or resource guarantees. These answerable facts were
not used by the earlier M8 holdouts. They were checked against the staged
Python 3.12.16 tutorial and frozen catalog before any retrieval or model probe.
The assistant source-reviewed the targets at the user's prior request; see
the [review record](evidence/m8/tokenwise-vector-fusion-v2-review.json). The
user asked to continue with the evaluation; this does not constitute a separate
case-by-case human review.

The revised method uses 200-character chunks with 40-character overlap to fit
the observed 256-token model runner context. Full retrieval scoring remains
pending; the frozen protocol requires two runs, 8/8 exact support each time,
and zero false supports on the four controls.
