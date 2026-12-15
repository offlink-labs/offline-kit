# M5 offline model benchmark findings

December 14, 2026 ET · MacBook Air M5 · 24 GiB · macOS 26.4.1 · Ollama 0.40.21

**Recommendation.** Evaluate Qwen 3 4B Instruct 2507 next in Offline Kit’s live retrieval pipeline and on the 8 GB M1. Keep Gemma 3 1B as a lightweight fallback candidate. No application defaults changed.

All 200 scored requests completed with external network access blocked. Each model answered 20 synthetic questions twice. The second pass reversed the order of supplied notes. Full credit required the expected answer and exactly the required source IDs. The two passes share questions.

| Model | Full credit | Facts /16 | Refusals /8 | Languages /8 | Code /8 | Cold first token (s) | Warm median (ms) | Tokens/s | Peak swap growth (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| qwen3:4b-instruct-2507-q4_K_M | 30/40 (75%) | 11 | 7 | 8 | 4 | 4.65 | 134.6 | 43.24 | 668.31 |
| gemma3:12b | 24/40 (60%) | 12 | 0 | 8 | 4 | 22.96 | 1165.9 | 6.78 | 3599.56 |
| qwen2.5-coder:3b | 15/40 (37.5%) | 5 | 0 | 8 | 2 | 3.63 | 103.3 | 49.07 | 24.75 |
| aya-expanse:8b | 14/40 (35%) | 6 | 0 | 8 | 0 | 10.97 | 282.2 | 17.59 | 2768.63 |
| gemma3:1b | 9/40 (22.5%) | 3 | 1 | 5 | 0 | 1.83 | 43.2 | 106.21 | 0.0 |

## Interpretation

- Qwen 3 4B led overall. Gemma 3 12B led on source-based answers with correct citations, 20/24 versus 19/24. Gemma 3 12B recognized all eight unanswerable trials but cited notes every time. Qwen 3 followed the no-citation rule on seven.
- Every model missed G4 in both orders. The correct result was 19 jars after shipping 13 of 32. Verify arithmetic independently even when the sources are correct.
- Gemma 3 1B was fastest. Aya Expanse reached a critical system pressure reading. Swap was already around 16 GiB at the start. Host activity and run order affect these measurements.
- The language cases measured extraction and the programming cases measured output prediction. Use a larger independent set and live retrieval before changing defaults.

[Interactive report](run/comparison.html) · [Method and rerun instructions](README.md) · [Raw responses](run/responses.jsonl) · [Memory samples](run/resources.jsonl)
