# M5 USB flash acceptance · configuration D

**8 passed, 2 deferred, 0 failed.** The interruption result covers a local Ollama model upload. The online installer was not exercised. No release approval was granted.

[Machine-readable evidence](M5-USB-results.json) · [Merged change](https://github.com/offlink-labs/offline-kit/pull/21)

The same candidate used on the encrypted SSD was extracted into a new folder. Build `0b271f248d89a2ce21018fc268c70d7da7483a06` shares the Git tree of merge `dd27d59846435992de82e0305d38b4044324bbe6`. All 1,651 candidate files matched their hashes after testing.

Archive SHA-256 `89670a6ba26cca14993ecb0497a64747bbbabb27d16acc7e6798eb93d5f7e151`

MacBook Air M5, 24 GB, macOS 26.4.1, Chrome 159.0.8154.59 and Ollama 0.40.21. The 123 GB SanDisk 3.2Gen1 USB flash drive uses unencrypted APFS with ownership disabled. Storage probes passed. This existing-runtime trial used synthetic content, an isolated Python 3.12.16 environment and locally available models. The SSD test used different FastAPI and Uvicorn versions.

## Observed results

| Check | Result | Evidence |
|---|---|---|
| D/existing | pass | Occupied kit port refused startup. Host Ollama on 11434 retained its original PID before, during and after kit use on 11435. |
| D/login | pass | Default launcher opened the local app directly in a new Chrome session on a signed-in Mac. No logout or optional login configuration exercised. |
| D/models | pass | Gemma 3 1B and Qwen 2.5 Coder 3B answered after separate unloads and reloads in all three runs. See timings below. |
| D/index | pass | Four documents indexed. Second run recorded four unchanged, zero new, zero deleted and zero errors. Catalog verification passed before and after testing. |
| D/search | pass | Browser search for Brindlehaven found exactly one matching document, knowledge/docs/brindlehaven.txt. |
| D/chat | pass | The browser session sent a question through the Chat API. The answer identified the cobalt cabinet. The citation matched the file, excerpt, SHA-256 and current evidence endpoint. An unrelated question returned HTTP 503 with a no-match message and zero citations. |
| D/offline | pass | Standard launcher restarted with Wi-Fi powered off. Both models, search and Chat passed. Default routes persisted, so a separate run blocked outbound IPv4 and IPv6 for the app and Ollama and limited Chrome to loopback. Both runs passed. |
| D/interruption | pass | Cancelled a local upload to the kit Ollama blob API at 8 MiB. HEAD returned 404 after cancellation. Retry returned 201, then HEAD returned 200. Both model manifests and all layers verified. The synthetic file stayed intact. This covers local transfer recovery only. Online installer cancellation remains untested. |
| D/eject | deferred | Deferred at request to keep the USB drive mounted. |
| D/reconnect | deferred | Deferred with physical ejection. A software restart cannot establish reconnect behavior. |

## Model timings

Seconds from request to complete short response following a model unload. Single observations include load time and are sensitive to file caching. They do not measure drive throughput.

| Model | USB normal | USB restricted | USB Wi-Fi off | SSD Wi-Fi off |
|---|---:|---:|---:|---:|
| gemma3:1b | 1.327 | 0.568 | 2.597 | 2.09 |
| qwen2.5-coder:3b | 1.139 | 4.643 | 6.176 | 4.156 |

During the Wi-Fi-off run both models recorded macOS memory pressure level 1. The supplemental restricted run started the kit server and Ollama directly under the network restriction. The standard Wi-Fi-off run used the documented launcher.

Wi-Fi was restored after 20.9 seconds. Trial ports 11435 and 8011 were closed, the original host Ollama service remained available, and the USB drive was left mounted. The adjacent offline-kit folder retains the test copy for later ejection and reconnect checks.
