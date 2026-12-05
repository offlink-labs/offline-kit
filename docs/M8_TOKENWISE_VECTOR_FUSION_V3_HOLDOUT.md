# M8 tokenwise vector fusion v3 holdout

Frozen on 2026-11-16 before retrieval or model probes. The fresh machine-readable
holdout is [here](evidence/m8/tokenwise-vector-fusion-v3-holdout.json), SHA-256
`05f04082ab7a8c23238fc33f314bf756112b18766911bc07efdf670ba5f41c26`.

The 12 cases cover eight unused Python 3.12 tutorial facts about function
return values, docstrings, function objects, and local/global/nonlocal scope,
plus four unsupported limits. Before freezing, each positive anchor was
verified in the source and in at least one 200-character chunk. Each such
chunk contains at least two meaningful original-query terms, so each positive
case can satisfy the frozen support rule. The reviewer record is an assistant
source review at the user's prior request; it does not claim independent
human approval.

The method stays fixed at 200-character chunks with 40-character overlap,
top 50 per ranking lane, RRF `k=60`, and top four context passages. Two repeats
are required; this holdout has not been scored yet.
