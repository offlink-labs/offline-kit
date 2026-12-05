# M8 answer-quality context v5 holdout

This holdout was frozen on 2026-11-16 before changing or evaluating the
candidate chunk-offset and paragraph-boundary logic. It contains eight fresh
facts from the stored Project Gutenberg front matter and four controls for
bibliographic details absent from the source.

- [Machine-readable cases](evidence/m8/answer-quality-idf-rrf-v5-holdout.json)
- [Source and anchor checks](evidence/m8/answer-quality-idf-rrf-v5-source-check.json)
- SHA-256: `2952610bb66bcc084b3230b19ff04ee46fd50b92c4596ca7f9dcff5134af7b0f`

All eight positive anchors are exact source substrings, appear in a 200-character
evaluator chunk, and overlap at least two query terms. Positive target strings
were checked against all previously frozen M8 holdouts and none were reused.
The source contains CRLF line endings, allowing the selector to exercise the
boundary handling that failed in v4. No retrieval or model probes ran before
freeze.

## Fixed comparison

Compare unchanged strict FTS with the frozen IDF-weighted RRF ranking. The
candidate carries exact source offsets through existing chunking and expands
selected hits to complete paragraphs using LF/CRLF-aware boundaries. Keep the
`gemma3:1b` answer prompt, model, 2048 context and 256 output-token limits, four
passages, and 6000-character cap fixed. Run two repeats through isolated,
cloud-disabled Ollama at `127.0.0.1:11435`. Review every answer and citation.
Raw answers remain in ignored runtime storage.

Acceptance requires at least 7/8 correct-and-cited positives and 4/4 clear
control declines per repeat, no material hallucinations, and no regression on
positive answers strict FTS supports. The candidate remains diagnostic and does
not change production retrieval.
