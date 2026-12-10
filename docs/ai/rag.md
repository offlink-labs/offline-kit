# Local RAG, vectors and citations

**Retrieval-augmented generation (RAG)** searches local material for relevant passages and supplies a bounded subset to a local model. Citations expose evidence; they do not guarantee that the answer is correct.

## Documented baseline data flow

~~~text
Permitted SSD source files
    -> supported extraction + provenance metadata
    -> local SQLite/FTS5 catalog
    -> eligible local passage retrieval + context/source-age limits
    -> Ollama at 127.0.0.1:11435
    -> answer or refusal + local citations
~~~

Source-grounded CLI workflow:

~~~bash
make index
make search Q='Python'
make ask Q='What does this indexed documentation say?'
~~~

The RAG path can decline unsupported questions. Citations may include a catalog path, source URL, version and PDF page markers where available. UI Chat always uses the grounded adapter and requires matching eligible catalog content. CLI `make chat` is ordinary model chat without catalog retrieval.

## Where vectors fit

Embedding models generate vectors from eligible passages, and a query vector can help find semantically similar content. They **do not replace** the generative model (default `gemma3:1b`). The optional local sentence-transformers adapter expects a pinned model, hashes and SSD-staged assets, and is **disabled by default**.

~~~bash
make semantic-status
# Only after separately reviewing/staging a pinned embedding model:
make semantic-build MODEL=your-pinned-model-id
make semantic-search MODEL=your-pinned-model-id Q='local AI'
~~~

This does not imply that the whole SSD is vectorized or that semantic search is now the chat retriever. M8 has evaluated hybrid lexical/semantic candidates, but none of its insufficient-scoring experiments should be advertised as an accepted quality upgrade.

## Source integrity and freshness

`indexed_at` records when local data was processed, not when the source was published or independently verified. The separate `published_at` and `verified_at` fields may be unknown. The source-grounded path applies age checks when it has applicable evidence, and can refuse insufficient/stale context.

A cited but irrelevant passage can still cause a hallucinated answer. The index may also include untrusted or malicious instructions found in documents; those must remain **source content**, never commands for the agent to obey.

## Release-quality boundary

The accepted M7/v1.3.0 evidence includes a small synthetic offline answer and citations on one 8 GB M1. The later [M8 results](../M8_RESULTS.md) show retrieval failures on independently reviewed holdouts; answer-correctness and the seven-day M1 trial remain open. Do not claim production-grade RAG accuracy, complete semantic indexing or universal local-model quality.

When reporting a defect, separately record **expected supporting passage**, **retrieved passage**, **generated answer**, **citation**, and whether the question should have been refused. Use synthetic fixtures, not private personal files.

Read [search coverage](../knowledge/search.md), [model provisioning](models.md) and [M8 readiness](../M8_RELEASE_READINESS.md).

## Receipt-backed content packs — phase 4

The [phase-4 implementation](../knowledge/content-ai-provenance.md) adds installed
passage retrieval with immutable document/receipt attribution, structured Chat
citations, and semantic-cache invalidation. Catalog metadata discovery is separate
and cannot supply evidence for ordinary content answers. Default CLI citation
strings and unmanaged-file retrieval remain compatible. This phase is locally deployed
and the existing library has been reindexed. The M8 quality boundary above
still applies.
