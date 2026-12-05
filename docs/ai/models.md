# Local models and hardware compatibility

Offline Kit integrates **Ollama** for local inference. The Ollama runtime runs on macOS while managed model weights are intended to reside on the SSD under `models/ollama/`. Offline Kit does not redistribute third-party weights.

## What is verified

| Item | Status | Limit |
| --- | --- | --- |
| `gemma3:1b` | **Configured default** in `Makefile` and `config/ai.json` | Small synthetic M1 workload; not general answer-quality acceptance |
| Other Ollama model tags | **Configurable, not comprehensively tested** | Must already be present locally; evaluate compatibility and RAM per tag |
| Semantic embedding model | **Opt-in; disabled by default** | `semantic.enabled` is false and `semantic.models` is empty |
| LM Studio and direct llama.cpp backends | **Not claimed as shipped integrations** | Ollama support does not establish other backends |

The managed Ollama process binds to `127.0.0.1:11434`. Its startup refuses to attach to an unrelated process occupying that port. Quit a conflicting Ollama desktop app cleanly rather than forcibly killing processes.

~~~bash
make doctor
make chat
make chat MODEL=your-already-provisioned-tag
~~~

For source-grounded queries, `make ask Q='...'` uses the separately configured `rag.default_model` and supports a CLI `MODEL` override. Changing model defaults or runtime parameters is a separate reviewed engineering task, not a documentation-only adjustment.

## Choosing an alternative

Select candidates based on **measured** offline behavior, not model size marketing:

1. Record the publisher, license, exact model tag, quantization, and weight/download size.
2. Ensure the model and all dependencies are on the SSD before disconnecting.
3. Test startup, local inference, source-grounded questions and explicit refusal cases.
4. Measure response latency, peak memory, swap, output correctness and citation behavior on the actual target Mac.
5. Keep the known-good configuration and rollback steps.

The 8 GB M1 acceptance reported **629.13 MiB swap growth** and warning pressure during its documented workload. This is neither a guarantee nor a prediction for other models, workloads or devices. Do not advertise broad 7B/14B support without measured evidence.

## Embeddings are not generative models

Embedding models transform eligible text passages/queries into vectors for similarity retrieval. They do **not** answer questions directly. The optional semantic adapter requires a pinned sentence-transformers model under `models/embeddings/`, a valid `offline-kit-model.json` manifest with identity/version/hash, and local dependencies. It uses local-file loading with no hosted fallback.

~~~bash
make semantic-status
# After an approved model has been staged and configured:
make semantic-build MODEL=your-pinned-model-id
make semantic-search MODEL=your-pinned-model-id Q='offline documents'
~~~

Don't run these commands as an invitation to fetch unverified weights automatically. See [content setup](../CONTENT.md) and [RAG](rag.md).

## Compatibility evidence to share

A useful report includes device/OS/RAM, exact model tag and quantization, local assets, test prompts (synthetic only), latency/memory/swap metrics, output accuracy, disconnected behavior and known failures. No broad alternative-model matrix is currently accepted.
