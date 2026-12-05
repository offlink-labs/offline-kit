# Source-scoped absence implementation — 2026-11-14

## Result

The three previously blocked unsupported-detail controls now retrieve complete,
scoped source units and return cited answers from the unchanged default model
configuration:

| Case | Complete source scope | Outcome |
| --- | --- | --- |
| BR09: maximum size for `Path.read_text()` | Complete Python 3.12 and 3.13 method entries | Reports that neither entry states a maximum file-size limit; cites both editions. |
| BR10: countries certified by the stored eBook notice | Complete local-law notice paragraph | Says the paragraph lists no countries with those reuse rights and includes its direction to check local law. |
| BR11: semantic version in the Gutenberg front matter | Complete metadata header through the book-start marker | Reports that the header has no field labeled semantic-version; does not mistake eBook #1342 or its dates for a semantic version. |

The solution handles explicit API lookups, matching notice sections/paragraphs,
and structured metadata headers. It only makes absence claims inside a complete
unit that fits the context budget. Ambiguous matching units or oversized units
fail closed. Exact structured fields are answered from their source-body labels;
provenance metadata is kept out of complete-scope synthesis prompts. Ordinary
prompts retain their previous citation context. Model, context/output limits,
retention, and all runtime settings are unchanged.

The six-case synthetic set was frozen before implementation. A separate
two-case metadata-versus-citation set was frozen before the citation-metadata
prompt correction. Retrieval and assistant-scored answer checks passed **8/8**.
Seven answers came from exact structured extraction and one positive notice-list
answer used the default local model. These sets are assistant-authored, now
exposed, and awaiting human review; they are regression evidence, not blind
acceptance benchmarks.

## Remaining quality gate

The final 24-case M8 run preserved **19/19** supporting-context checks and all
five intended pre-generation retrieval refusals. It produced 19 answers without
service errors or truncation, but answer quality still fails. Clear remaining
failures include false evidence denials for M8-05 and M8-09, an incomplete M8-11
answer, and no substantive edition comparison for M8-18. Human answer review is
still pending. M8 therefore remains open and the seven-day M1 trial was not
started.

## Verification and boundaries

- Full test suite: **408 passed**; the focused source-absence suite: **10 passed**.
- `bash -n bootstrap.sh`, `make plan`, and `make content-plan PROFILE=starter` passed in the disposable worktree.
- The OS sandbox wrapper could not start (`sandbox_apply: Operation not permitted`); tests ran directly. Local model calls targeted only `127.0.0.1:11434`; physical network disconnection was not verified.
- No download, catalog/source edit, model change, or configuration change occurred. The actual 24-case raw report remains under ignored SSD runtime storage.
- No M1 trial, human answer approval, hosted CI, or M8 closeout is claimed.

[Machine-readable evidence](evidence/m8/source-absence-results.json) records the
frozen-set, code, config, and raw evaluation report hashes.
