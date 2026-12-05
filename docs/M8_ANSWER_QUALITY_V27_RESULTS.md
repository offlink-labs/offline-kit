# M8 answer-quality v27 results

Status: two approved paired repeats completed; the candidate failed the
no-regression gate and v27 is retired from tuning. No production behavior or
runtime settings changed.

- Accepted holdout SHA-256:
  `dc61439a184414466790243803be004842428a2953c8900aba66c3721954d679`.
- Source SHA-256:
  `fc6231d66e0a1d835aea66aab32cc615f13cc096f8dc73c48a2cc3ea87466156`.
- Frozen candidate SHA-256:
  `3862ed0bf1a5e4b5ebcb5bed0561c49759fece106cd5e74d7139c4b98ff77486`.
- Isolated catalog SHA-256:
  `5b830a7b8df06cff327b6ba550cf167d9123617853d8ca56e9862861a2286f73`;
  it contained only the accepted NASA source.
- In both repeats, weighted RRF answered **7/8** supported questions with
  cited, source-supported context and declined all **4/4** unsupported numeric
  controls. Strict FTS answered four positive cases before candidate validation.
- The no-regression gate failed on case 03: strict FTS returned a supported
  “less than 200 years” answer, while weighted RRF refused it as a distance or
  depth request. The evaluator's `how long` extent rule had misclassified a
  duration question. This was deterministic across both repeats.
- Each repeat generated 11 model answers. Raw answer reports remain private in
  the ignored runtime workspace; their SHA-256 hashes are in the
  [machine-readable aggregate](evidence/m8/answer-quality-v27-results.json).
- Ollama ran with cloud features disabled and a loopback-only endpoint. No
  production catalog, configuration, or model settings changed.

After v27 was retired, commit `b4983dc` fixed the generic duration-versus-length
classification in the evaluation-only validator. Four synthetic checks now
cover high-IDF recall, low-IDF refusal, duration intent, and length intent.
The full suite passes 521 tests. The v27 holdout is exposed and must not be
rerun; another candidate requires a fresh source, holdout, and exact-hash
approval. See the [holdout](M8_ANSWER_QUALITY_V27_HOLDOUT.md),
[catalog record](evidence/m8/answer-quality-v27-catalog.json),
[acceptance record](evidence/m8/answer-quality-v27-user-acceptance.json), and
[source provenance](evidence/m8/nasa-spaceplace-comets-v27-provenance.json).
