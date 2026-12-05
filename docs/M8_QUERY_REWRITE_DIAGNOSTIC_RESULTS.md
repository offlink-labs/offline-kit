# M8 query rewrite diagnostic

## Outcome

The private diagnostic runner now records sanitized request, parsing, and
validation failure categories without retaining invalid model output. The
reviewed [12-case holdout](M8_SEMANTIC_RETRIEVAL_HOLDOUT.md) was run twice
against the unchanged catalog. On both runs strict FTS supported **0/8**
answerable references. The local `gemma3:1b` rewrite produced only 1/8 valid
term lists on the first run and 2/8 on the repeat; the valid lists yielded no
FTS candidates, so rewrite support was **0/8** on both runs. The other responses
were rejected because at least one term contained whitespace. All four
unsupported controls were blocked before any rewrite call on both runs.

This is a failed query-rewrite diagnostic, not evidence for changing production
retrieval. It confirms that the prior 0/8 result included a major output-format
failure: the model commonly returned multiword phrases where the constrained
query expected single terms. The valid-term cases also produced no candidates.
No source excerpts were sent, no answers were generated, and no index, model,
runtime setting, or production retrieval code changed. Full private reports
remain in the ignored local runtime and contain accepted terms, counts, and
sanitized error categories only.

The holdout is exposed and must not be used to tune or select another candidate.
Any further retrieval comparison requires a separately frozen and reviewed set.
M8 remains open; the M1 trial remains deferred.

See [aggregate evidence](evidence/m8/query-rewrite-diagnostic-results.json) and
the six [runner tests](../tests/test_m8_retrieval_diagnostic.py).
