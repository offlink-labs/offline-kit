# Offline Kit model comparison

Open [comparison.html](run/comparison.html) in a browser. Expand a question to inspect its notes, expected result and both responses from each model. All inputs are synthetic. The report requires no CDN, server or network.

## Repeat on the same Mac

Use Python 3.11+ on macOS with the Ollama app in Applications, sandbox-exec available and port 11527 free. Run from this directory. Allow 20 GB of working space on the target APFS volume. The existing model sources must already be installed. The benchmark will not download models or change the kit configuration.

```sh
python3 -m unittest -v test_benchmark
python3 run.py results-02
```

To test a different SSD, give the output a new absolute path on the desired volume. Set `--kit` or `--host` to custom Ollama model directories containing manifests and blobs. The runner prefers the kit for matching tags. Cross-volume sources are copied. Same-volume files use APFS clones. Each staged layer is verified against the local manifest. The combined runner removes only its own temporary model directory. Output must be a new directory. Preserve partial runs after errors.

To regenerate the included report without loading models, run `python3 report.py run`. The report generator checks the original input hashes and recorded scores and rejects missing or duplicate trials. Machine-readable evidence includes the [run settings and model hashes](run/run.json), [streaming measurements and responses](run/responses.jsonl), [memory samples](run/resources.jsonl) and [summary](run/summary.json).

## Method

- The order is Gemma 3 1B, Qwen 2.5 Coder 3B, Qwen 3 4B Instruct 2507, Aya Expanse 8B, Gemma 3 12B. Each block starts with an empty isolated Ollama instance or a verified unload. The local-only service uses a macOS network profile. IPv4 and IPv6 outbound controls must fail before any inference. Host Wi-Fi and the usual Ollama server are left alone.
- The same generate endpoint, 2,048-token context, temperature zero, seed 17 and 64-token cap apply throughout. The model's own template is retained. A counting request before and after each block measures startup and sustained generation. The median warm first-token interval uses the 40 scored trials. The cold observation includes model load with the OS file cache in its current state.
- Eight English evidence questions, four unanswerable questions, four questions in Spanish, French, Portuguese and Arabic, and four small code or SQL problems run twice. Only source order changes. The second code pass checks repeatability. Each of the 40 responses has equal weight, so the 20 distinct questions remain the relevant sample size.
- Strict matches use case folding, Unicode normalization, decimal digit normalization, comma spacing and limited punctuation trimming. Bracketed source IDs are compared as a set. A correct value with a wrong ID earns answer credit only. Extra text can cause a miss even if a human would accept the answer. A refusal must be UNKNOWN without citations. Incorrect answers and incorrect refusals are visible separately in the raw responses. No generated code is executed.
- Pressure and swap reflect the whole Mac, sampled about every half second including load. They include other apps, may miss short peaks and are affected by run order. The baseline is reset per model. Do not treat these as model-specific RAM requirements.
- The study isolates generation using fixed notes. It does not exercise the live document index, the browser's retrieval and citation machinery, long conversations or automatic model switching. The four language cases check extraction, not translation quality. The programming questions test output prediction, not code authoring. All-MiniLM is an embedding model and is excluded.

## Files

`stage.py` copies the five named models, `loopback.sb` restricts Ollama, `benchmark.py` measures responses and resources, `cases.json` defines the questions and answer keys, `report.py` scores and renders results, and `run.py` runs the steps together. Only synthetic responses are saved. Treat new responses as untrusted text.
