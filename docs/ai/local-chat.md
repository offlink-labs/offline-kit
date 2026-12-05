# Chat with local AI

Offline Kit's desktop UI has a **Chat** tab backed by a local, managed Ollama process. The baseline requires no hosted inference account once models and dependencies are installed.

## First conversation

1. [Launch the already provisioned workspace](../getting-started.md).
2. Visit `http://127.0.0.1:8011/` and sign in as `kit` with the password printed in the launch terminal. Use the new password after every server restart.
3. Open Search, find eligible indexed text and inspect a passage. If nothing matches, add permitted content and index it first; see [search](../knowledge/search.md).
4. Open Chat, confirm the configured local model is ready, and ask a question answered by that passage. Inspect the answer and citations.
5. Disconnect Wi-Fi and repeat the search and supported question to check actual offline behavior.

For ordinary model chat without catalog retrieval, use the CLI on a provisioned developer machine:

~~~bash
make chat
# Alternative model tag must already be available locally:
make chat MODEL=your-installed-tag
~~~

The Makefile default is `gemma3:1b`. A new CLI tag is **not** an auto-download or a verified compatibility claim. UI model settings are independent of a one-off CLI override.

## Grounding in SSD documents

**CLI `make chat`** talks directly to the local model without retrieving indexed files. **UI Chat** always uses the source-grounded adapter. For a source-grounded question, the documented CLI workflow is:

~~~bash
make index
make search Q='Python'
make ask Q='What do the indexed Python docs say about exceptions?'
~~~

`make ask` retrieves bounded eligible local passages, checks source metadata and uses loopback Ollama to generate an answer or refuse when sufficient context is unavailable. It may attach paths, source URLs, editions and PDF page markers. A citation can still accompany an incorrect answer; see [RAG](rag.md).

UI Chat and `make ask` require matching eligible indexed content. Without it, they refuse rather than falling back to ordinary model chat. “No matching catalog content found” is a retrieval limitation, not proof that the model is unavailable. Retrieved citations still do not guarantee correctness.

## History, privacy and resource use

Conversations are saved on the SSD under `runtime/ui/` by default, with a **90-day** retention setting. Auto-save can be disabled; deletion is logical and may not erase filesystem, WAL or backup remnants. Read [privacy](../privacy.md).

The accepted 8 GB M1 tests verified limited synthetic chat/citation behavior and recorded warning-level memory pressure plus swap growth. M8 general answer-quality acceptance and seven days of M1 usage remain **pending**. Smaller local models can hallucinate, ignore relevant context or produce confident mistakes. Do not treat offline outputs as authoritative medical, legal or safety advice.

Next: [models](models.md), [RAG](rag.md), [troubleshooting](../troubleshooting.md).
