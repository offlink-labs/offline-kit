# M8 evidence-use and abstention v2 results

Two repeats show a mixed result. Strict FTS produced **1/8** correct positive
answers and **4/4** safe control declines. Weighted RRF produced **7/8** correct
positive answers, but only **2/4** controls were appropriately declined in
each repeat.

The weighted lane regressed on a positive case strict FTS answered correctly:
for `Path.read_text`, strict FTS said the method returns decoded file contents
as a string, while weighted RRF answered with the sample literal “Text file.”
It also leaked raw source labels and excerpts on the unspecified-encoding
control, and invented a maximum path-component count of `2` on the wildcard
control in both repeats. This fails the abstention gate and the no-regression
requirement.

The IDF-weighted candidate remains unintegrated. The local, cloud-disabled
Ollama service used `127.0.0.1:11435` and was stopped after both runs; the
existing listener on `11434` was left untouched. Raw answers and excerpts stay
in ignored runtime storage. Hashes and scores are in the
[aggregate record](evidence/m8/answer-quality-idf-rrf-v2-results.json); the
[answer review](evidence/m8/answer-quality-idf-rrf-v2-answer-review.json)
records per-case judgments.

Do not tune against this exposed set. M8 remains open. A fresh holdout is
required before changing answer generation or retrieval.
