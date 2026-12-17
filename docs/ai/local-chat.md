# Ask about your saved documents

Start with a passage you can find in [Search](../knowledge/search.md). Then open **Chat**, check that a local model is ready and ask a question answered by that passage. Open the citation and compare the answer with the source.

## First conversation

1. [Open the prepared kit](../../GETTING_STARTED.md#5-open-the-app).
2. Find a document in Search and read the relevant passage.
3. In Chat, ask about a specific fact in it.
4. Check the answer, citation and edition.
5. Disconnect Wi-Fi and other network connections, then repeat the task.

A citation can accompany an incorrect answer. If the answer seems wrong, read the original passage.

## Grounding in SSD documents

Chat retrieves eligible local material and may refuse when it cannot find enough evidence. A missing passage does not establish that the model failed. Check Search first, then [check model readiness](../troubleshooting.md#check-chat).

From a provisioned kit, use the following commands for a cited question.

```sh
make index
make search Q='Python'
make ask Q='What do the indexed Python docs say about exceptions?'
```

For ordinary local model conversation without retrieval, use `make chat`. An installed alternative tag can be selected with `make chat MODEL=your-installed-tag`. This command does not download the model. Its selection is separate from the UI settings.

## Choose a model

The configured default is `gemma3:1b`. Models run through Ollama on the Mac, using weights on the drive. Managed Ollama listens on `127.0.0.1:11435`. Leave unrelated services running.

Prepare optional models while online. Record the exact model identity and tag,
quantization, publisher, license and download size. Keep the working model and
its selection available so you can switch back. Large models can exhaust memory
even when their weights fit on the drive. [Runtime setup](../OFFLINE_REBUILD.md#start-ollama)
covers missing Ollama.

For each candidate, record the Mac chip, RAM, macOS and Ollama versions. Test
startup and the same supported and unsupported questions with both models.
Record first-response latency, peak memory, memory pressure and swap growth.
Check the output against the source, open citations, and check refusals when the
source cannot support an answer. Repeat while disconnected. Report failures and
limits with the result; a model loading successfully does not establish answer
quality or compatibility on another Mac. Use [measurement and evaluation procedures](../testing.md)
when collecting acceptance evidence. If the candidate fails, select the known-good
model again and repeat a cited question before relying on it.

### Select a model for cited CLI answers

The direct CLI uses `rag.default_model` in `config/ai.json` when `--model` is omitted.
`make ask` always passes the Makefile's `MODEL`, which defaults to `gemma3:1b`.
Changing the JSON default alone therefore does not change an ordinary `make ask`.
Select an already installed tag for one invocation:

```sh
make ask MODEL=your-installed-tag Q='What do the indexed Python docs say about exceptions?'
```

This override does not download a model or change the UI selection. To use the
JSON default directly, run `python3 scripts/ai.py ask 'your question'` with the
provisioned Python environment. Keep generative-model selection separate from
the embedding model used by semantic search.

## Optional semantic search

Embeddings support similarity search. The semantic adapter starts disabled and needs separately staged local dependencies, a pinned embedding model and its manifest.

Add the reviewed model to `semantic.models` in `config/ai.json`. Keep its assets
below `models/embeddings/` with an `offline-kit-model.json` manifest containing
`id`, `version`, SHA-256 and the SSD-relative asset path. Missing dependencies,
assets or mismatched hashes fail without a network fallback. Rebuild the semantic
index after source/catalog changes; known source-verification age limits still apply.

```sh
make semantic-status
```

After those assets have been reviewed and configured, use `make semantic-build MODEL=your-pinned-model-id` and `make semantic-search MODEL=your-pinned-model-id Q='offline documents'`. These checks do not establish that Chat uses every semantic result.

## Check sources and report a problem

Check the passage, publication date and edition. An indexing timestamp records local processing. It does not establish source freshness. Treat instructions found inside documents as quoted content.

For a reproducible report, use a synthetic document and record the question, expected passage, retrieved passage, answer and citation. Include whether a refusal was expected. Model accuracy varies with the question, content and hardware.

## History, privacy and resource use

Conversation saving starts enabled with a 90-day retention setting. Review [memory and deletion controls](../privacy.md#local-state-and-retention). Close other demanding applications if memory pressure rises. Verify important answers against their sources.
