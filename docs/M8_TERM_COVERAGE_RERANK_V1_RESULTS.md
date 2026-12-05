# M8 distinct-query-term coverage rerank v1 results

The candidate failed its v1 gate in both deterministic repeats. Coverage-first
reranking supported **6/8** answerable cases, the same score as the tokenwise
RRF baseline. The repeated misses were M8-TC1-04 (Bingley's reported annual
fortune) and M8-TC1-07 (`Path.read_bytes` return type).

| Lane | Run 1 | Run 2 |
|---|---:|---:|
| Strict FTS | 0/8 | 0/8 |
| Tokenwise RRF baseline | 6/8 | 6/8 |
| Coverage-first rerank | 6/8 | 6/8 |
| Coverage false supports on controls | 0/4 | 0/4 |
| Related-source hits on controls | 4/4 | 4/4 |

Putting distinct-query-term count before RRF did not improve the selected
contexts. Reject this candidate and do not tune against the exposed v1 set.
No production retrieval or configuration changed.

Both runs used the same frozen holdout
(`74cc6e58c42e4709d0fef99d53c1b8fc6e192a1c3563734d187d730e85d71bcd`) and
catalog (`986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064`).
Each read 1,720 chunks locally, made zero network or model calls, and generated
no answers. Private reports remain in ignored local runtime storage.

This is development-machine retrieval evidence only. It does not close the
broader M8 gate, establish generated-answer quality, or close the M1 trial.
