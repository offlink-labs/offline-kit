# M8 tokenwise vector fusion: preflight result

The frozen evaluation did not produce retrieval scores. The approved local
`all-minilm:l6-v2` model loaded from the verified SSD store in an isolated
Ollama 0.40.15 process on `127.0.0.1:11435`, with cloud disabled. The first
64 of 344 catalog chunks embedded successfully. The next 64-item embedding
request returned HTTP 400. Ollama's model runner reported a 256-token context
for this model. No query embeddings, holdout ranking, or answer generation
occurred. The temporary service was stopped; the listener on port 11434 was
not changed.

This is an operational incompatibility between the frozen 900-character
chunking protocol and the available embedder endpoint. No retrieval score or
candidate conclusion can be drawn. Truncating or changing chunk boundaries
would change the retrieval method, so a new protocol and fresh holdout must be
frozen and reviewed before another retrieval probe. The approved model itself
was not rejected; the current chunking configuration was not evaluable with
it.

Machine-readable preflight record: [evidence](evidence/m8/tokenwise-vector-fusion-preflight.json).
