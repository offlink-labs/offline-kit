# SSD and USB model benchmark comparison

The same model manifests, prompts, inference settings and measurement code were used on the M5 MacBook Air with 24 GB RAM. The USB run selected the three requested models in their original relative order. Each answered 20 synthetic questions twice. External IPv4 and IPv6 connections were blocked for the model service.

First-token latency after unload includes model loading with the current filesystem cache. It is a single observation per model and drive. Warm latency is the median across 40 scored responses. Tokens per second comes from the separate warm counting probe. These metrics differ from the earlier complete-short-response acceptance timings.

| Model | SSD first token after unload (s) | USB first token after unload (s) | SSD warm first token (ms) | USB warm first token (ms) | SSD tokens/s | USB tokens/s | SSD score /40 | USB score /40 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen 3 4B Instruct 2507 | 4.653 | 7.673 | 134.6 | 122.5 | 43.24 | 43.75 | 30 | 30 |
| Aya Expanse 8B | 10.973 | 16.688 | 282.2 | 305.6 | 17.59 | 18.83 | 14 | 14 |
| Gemma 3 12B | 22.956 | 42.797 | 1165.9 | 961.0 | 6.78 | 7.12 | 24 | 24 |

| Model | SSD swap growth (MiB) | USB swap growth (MiB) | SSD peak pressure | USB peak pressure |
|---|---:|---:|---:|---:|
| Qwen 3 4B Instruct 2507 | 668.31 | 1463.87 | 2 | 4 |
| Aya Expanse 8B | 2768.63 | 2856.31 | 4 | 4 |
| Gemma 3 12B | 3599.56 | 2678.06 | 2 | 2 |

Pressure and swap describe the whole Mac, including other apps. Pressure codes are 1 normal, 2 warning and 4 critical. Filesystem caches were not cleared. The SSD and USB runs occurred at different times, and the USB run omitted the two smaller models that preceded these three in the SSD run. Differences cannot be attributed solely to storage.

The test uses supplied synthetic notes and strict answer/citation scoring. It does not test live retrieval, browser translation, long conversations or storage throughput.

[USB response explorer](usb-run/comparison.html) · [SSD baseline response explorer](ssd-baseline/comparison.html) · [Comparison data](drive-comparison.json)
