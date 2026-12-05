# M8 phrase retrieval transfer v6 results

The candidate failed the v6 gate in both repeats: fused retrieval supported
**6/8** answerable cases, below the required 8/8. The same misses occurred in
both runs: M8-PT6-06 (Bennet's account of the duration he had heard his wife's
nerves mentioned) and M8-PT6-08 (when function defaults are evaluated).

| Lane | Run 1 | Run 2 |
|---|---:|---:|
| Strict FTS | 1/8 | 1/8 |
| Tokenwise BM25 | 6/8 | 6/8 |
| Phrase only | 0/8 | 0/8 |
| Vector only | 3/8 | 3/8 |
| Fused | 6/8 | 6/8 |
| Fused control false supports | 0/4 | 0/4 |
| Fused related-source hits on controls | 4/4 | 4/4 |

The phrase lane did not retrieve any positive anchor because this set was
frozen to have no question phrase window in an anchor-containing chunk. Fusion
did not improve on tokenwise BM25. Reject phrase fusion as a proposed broad
paraphrase fix; do not tune against this exposed holdout. The prior v5 8/8 was
specific to its phrase-aligned targets and does not establish broad transfer.

Both runs used the same frozen holdout (`285cb915c53ba5f0f3f97c3fd6e9c8536fe0c0ab045275514994a38466bf0319`), catalog
(`986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064`), and
`all-minilm:l6-v2` model. Each embedded 1,720 chunks in 39 local model calls;
no answers were generated. The isolated server used `127.0.0.1:11435` with
cloud disabled, and was stopped after the runs. The existing `11434` listener
was left untouched. Raw reports remain in ignored local runtime storage.

The result manifest was corrected after an audit found that its first report
hash had been copied from v5. It now links the actual v6 run-1 private report;
both report hashes and the shared v6 holdout/catalog identities were verified.

This is development-machine retrieval evidence only. It does not establish
generated-answer quality or close the M1 trial.
