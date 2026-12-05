# PUBLIC-ALPHA-DOCS — AI-first documentation milestone

**Scope:** documentation only. No product code, dependencies, model selection, runtime settings, cloud access, SSD data or public repository visibility is changed. These docs **do not approve a public launch**.

## Strategy and audience

Lead with **local chat + local knowledge + a portable SSD** for technically curious Mac/local-AI users. Keep maps, emergency preparedness, media and mobile as discoverable optional modules, not the first-use promise.

## Artifacts

- Root README: concise product introduction and links to the canonical root Getting Started and Technical Guide documents, plus the topic guides.
- [Docs index](README.md), [getting started](getting-started.md), [local chat](ai/local-chat.md), [models](ai/models.md), [search](knowledge/search.md), [RAG](ai/rag.md), [architecture](architecture.md), [privacy](privacy.md), [troubleshooting](troubleshooting.md), [contributing](contributing.md).

## Documentation acceptance

- [x] Product value and offline first use described before advanced implementation details.
- [x] Provisioned runtime versus incomplete fresh clone clearly differentiated.
- [x] `gemma3:1b` identified as the configured baseline; no blanket alternative-model claims.
- [x] Optional semantic indexing described as disabled by default.
- [x] Catalog text-indexing versus metadata-only formats distinguished.
- [x] Citation and retrieval quality limitations, unknown freshness and M8 open gates disclosed.
- [x] Current README/setup structure preserved; detailed reference remains in the root Technical Guide.
- [x] Browser login and password rotation documented; UI grounded Chat distinguished from ordinary CLI chat.
- [ ] Independent alpha tester validates clean installation on a compatible device with an actual distributable bundle.
- [ ] Approved, real app screenshots/video added.
- [ ] Separate public-readiness scrub of history, metadata, author identities, content licenses and bundled assets.
- [ ] Public release explicitly authorized.

## Verification and release gates

Documentation was based on the repository's `Makefile`, `config/ai.json`, UI launcher, v1.3.0 release notes, M7/M8 evidence and existing docs. Editorial validation is **not** runtime test evidence. Repository-wide tests and device/network checks need their own execution records.

The documented v1.3.0 baseline remains private. M8 answer-quality/retrieval acceptance and seven-day target M1 trial are **not closed**. See [M8 readiness](M8_RELEASE_READINESS.md) and [results](M8_RESULTS.md).
