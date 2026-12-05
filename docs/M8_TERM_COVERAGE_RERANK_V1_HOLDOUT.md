# M8 term-coverage rerank v1 holdout

Frozen on 2026-11-15 before retrieval changes or probes. The machine-readable
holdout is [here](evidence/m8/term-coverage-rerank-v1-holdout.json), SHA-256
`74cc6e58c42e4709d0fef99d53c1b8fc6e192a1c3563734d187d730e85d71bcd`.

This fresh set contains eight answerable facts from the FEMA checklist,
Pride and Prejudice Chapters I and II, and Python 3.12 pathlib, plus four
unsupported controls. Every positive anchor was checked in a 200-character
chunk with at least two meaningful original-query terms. The targets were
reviewed against the scoped source text by the assistant at the user's prior
request. This is not independent human review.

The candidate method and its parameters were fixed before the holdout was
authored; the set has not been scored. See the [source check](evidence/m8/term-coverage-rerank-v1-source-check.json)
and [review](evidence/m8/term-coverage-rerank-v1-review.json).
