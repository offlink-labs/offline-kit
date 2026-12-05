# M8 original plus rewrite fusion v1 holdout

Frozen on 2026-11-15 before retrieval or model probes. The machine-readable
holdout is [here](evidence/m8/original-rewrite-fusion-v1-holdout.json),
SHA-256 `9922f760a0214dba231aef621923e8ce20a60f474b3db7d483b4752d817a5418`.

This fresh set has eight positive facts from the FEMA checklist, Python 3.12
pathlib, and Pride and Prejudice Chapter II, plus four unsupported controls.
All eight exact targets were found in source-hash-verified 200-character
chunks containing at least two meaningful original-query terms. Assistant
source review was requested by the user earlier; it is not independent human
review.

The query-rewrite plus original-term fusion method and parameters were fixed
before freezing. This set is for diagnostic comparison, not a blind benchmark.
It has not been scored. See the [source check](evidence/m8/original-rewrite-fusion-v1-source-check.json)
and [review](evidence/m8/original-rewrite-fusion-v1-review.json).
