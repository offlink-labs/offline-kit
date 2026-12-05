# M8 Chat query-rewrite holdout

Frozen before implementation or model inference. Machine-readable cases:
[`query-rewrite-holdout.json`](evidence/m8/query-rewrite-holdout.json),
SHA-256 `ab9c61f3fa2ffb907574056dc899ad9228cfc5af8e2805c424830b00ad5fbb09`.

The set has eight source-backed paraphrases and four unsupported numeric/detail
controls. The three staged Python documentation files were SHA-256 checked
against their records in the JSON. All eight expected answer passages were
found in the existing indexed catalog text. HTML markup can split visible
phrases in the source file, so this anchor check uses the indexed extracted
text, which is the text retrieval actually searches.

The questions and expected passages were prepared without retrieval probes,
model calls, or implementation edits. Human reference review is pending. This
is private evaluation evidence; the source documents and generated answers are
not included.

The experiment scope is Chat's no-result fallback using the already-configured
local model. Search, source content, index, model selection, context limits,
and other runtime settings remain unchanged. Rewritten terms are retrieval
hints only; a source passage must independently support the original question.
