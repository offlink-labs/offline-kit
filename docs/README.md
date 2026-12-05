# Offline Kit documentation

**Start with local AI.** Offline Kit is a Mac-first, local-first workspace that brings Ollama chat, local files and a searchable library together on a removable SSD.

## User guides

1. [Getting started](../GETTING_STARTED.md): provisioned SSD versus fresh setup, first offline test, safe shutdown.
2. [Local chat](ai/local-chat.md): ordinary model chat versus source-grounded answers.
3. [Models](ai/models.md): tested baseline, model storage and bring-your-own-model testing.
4. [Search](knowledge/search.md): indexing, supported formats and catalog limitations.
5. [RAG and citations](ai/rag.md): how local retrieval works, optional vectors and reliability limits.
6. [Troubleshooting](troubleshooting.md): common Mac, model, UI and indexing problems.

## Learn and contribute

- [Architecture](architecture.md): host/SSD boundaries, components, local data flow.
- [Privacy](privacy.md): network boundaries, history, source data and backups.
- [Contributing](contributing.md): reproducible changes, tests and licenses.
- [Documentation/public alpha acceptance](PUBLIC_ALPHA_DOCS.md): deliverables and open gates.

## Engineering reference

These friendlier guides do not supersede detailed implementation evidence:

- [Technical guide](../TECHNICAL_GUIDE.md)
- [Specification](SPEC.md) and [implementation plan](IMPLEMENTATION_PLAN.md)
- [Content and index pipeline](CONTENT.md) and [Ollama offline setup](OLLAMA_OFFLINE_SETUP.md)
- [UI reference](ui/README.md), [retention contract](UI_PRIVACY_AND_RETENTION.md)
- [M7 target-device acceptance](M7_M1_ACCEPTANCE.md), [M8 quality/release readiness](M8_RELEASE_READINESS.md)
- [Optional maps](maps/README.md) and [mobile/product plans](product/README.md)

**Status:** v1.3.0 is a private accepted baseline on a specific M1 setup. M8 retrieval/answer quality and its seven-day M1 trial are still open. Creating docs is not permission to publish this private repository.
