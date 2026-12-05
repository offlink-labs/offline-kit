# M8 tokenwise vector fusion v4 holdout

Frozen on 2026-11-16 before retrieval or model probes. The machine-readable
holdout is [here](evidence/m8/tokenwise-vector-fusion-v4-holdout.json), SHA-256
`22d8a122bbe37f6efe578db2a2d89bd6daafa0e6de7a8b07f2efc789a2bfe973`.

This broader holdout covers eight fresh facts across Python tutorial HTML, a
Pride and Prejudice chapter text, and FEMA checklist PDF text, plus four
unsupported controls. Each positive reference was found in a 200-character
chunk before freezing, and each anchor-containing chunk shares at least two
meaningful original-query terms. The assistant source review and the per-case
overlap audit are recorded separately; neither claims independent human
review.

The tested retrieval method is unchanged. This holdout has not been scored.
