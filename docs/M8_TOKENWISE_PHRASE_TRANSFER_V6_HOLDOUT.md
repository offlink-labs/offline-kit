# M8 phrase retrieval transfer v6 holdout

Frozen on 2026-11-15 before any retrieval or model probe. The machine-readable
holdout is [here](evidence/m8/tokenwise-phrase-transfer-v6-holdout.json), SHA-256
`285cb915c53ba5f0f3f97c3fd6e9c8536fe0c0ab045275514994a38466bf0319`.

The eight positive cases cover new facts from the FEMA checklist, two Pride
and Prejudice chapters, and the Python 3.12 tutorial. Each exact answer anchor
appears in an indexed 200-character chunk with at least two meaningful query
terms. No adjacent 2- or 3-word phrase window generated from any positive
question occurs in its anchor-containing chunk. This directly addresses the
v5 holdout's phrase alignment and allows a fair lane comparison. Four controls
request details absent from their scoped sources.

The target and control references were reviewed against source documents by
the assistant at the user's prior request. This is not independent human
review. See the [source check](evidence/m8/tokenwise-phrase-transfer-v6-source-check.json)
and [review](evidence/m8/tokenwise-phrase-transfer-v6-review.json).
No retrieval or model probe has been run on v6.
