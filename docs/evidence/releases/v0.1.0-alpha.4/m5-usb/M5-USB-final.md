# M5 USB acceptance after physical reconnect

All ten configuration D checks passed within the scope described below. **Chat missed an indexed fact on three attempts across two phrasings.** Release approval remains open.

[Full results and raw responses](M5-USB-final.json) · [Original pre-eject report](M5-USB-acceptance.md)

MacBook Air M5 with 24 GB RAM, macOS 26.4.1, SanDisk 3.2Gen1 123 GB APFS. Same PR #21 candidate as before eject. The SanDisk appeared on the USB bus before macOS exposed the volume. The storage probe passed after mounting. All 1,651 candidate files and the catalog verified before and after the new tests.

The app, Python environment, catalog, model data and translation assets ran from the USB. Chrome and the Ollama executable were installed on the Mac. The app and model server ran with external IPv4 and IPv6 blocked. Browser page requests were limited to loopback. No Wi-Fi change was needed. After unloading each model, Gemma 3 1B responded in 2.593 s and Qwen 2.5 Coder 3B in 6.174 s. The test services stopped and the USB remained mounted.

## Additional browser tests

Chat answered “cobalt cabinet” and displayed the correct supporting excerpt. An unrelated question returned no citations as expected. “When is the calibration lens checked?” returned Tuesday with the correct source. “Which weekday is the calibration lens checked at Brindlehaven Observatory?” failed twice and “What day is the calibration lens checked every week?” failed once. All three returned HTTP 503 with no catalog match. The same pattern occurred in the earlier internal test image.

The seven optional Bergamot assets were staged on the USB after reconnect and verified against the candidate manifest. All six translations completed and a saved translation reopened after page reload. For a railway platform, “andén” would be more natural than “plataforma”.

| Input | Output | Seconds |
|---|---|---:|
| The library opens at eight in the morning. | La biblioteca abre a las ocho de la mañana. | 0.825 |
| La biblioteca está cerrada los domingos. | The library is closed on Sundays. | 0.329 |
| The train leaves at 7:30 from platform 4. | El tren sale a las 7:30 desde la plataforma 4. | 0.111 |
| Necesito dos billetes para Madrid, por favor. | I need two tickets to Madrid, please. | 0.111 |
| Please do not open the red door. | Por favor, no abras la puerta roja. | 0.111 |
| El agua está fría, pero el café está caliente. | The water is cold, but the coffee is hot. | 0.097 |

## Configuration D checks across both sessions

- **D/existing** passed. Occupied kit port refused startup. Host Ollama on 11434 retained its original PID before, during and after kit use on 11435.
- **D/login** passed. Default launcher opened the local app directly in a new Chrome session on a signed-in Mac. No logout or optional login configuration exercised.
- **D/models** passed. Gemma 3 1B and Qwen 2.5 Coder 3B answered after separate unloads and reloads in all three runs. See the pre-eject report for timings.
- **D/index** passed. Four documents indexed. Second run recorded four unchanged, zero new, zero deleted and zero errors. Catalog verification passed before and after testing.
- **D/search** passed. Browser search for Brindlehaven found exactly one matching document, knowledge/docs/brindlehaven.txt.
- **D/chat** passed. The browser session sent a question through the Chat API. The answer identified the cobalt cabinet. The citation matched the file, excerpt, SHA-256 and current evidence endpoint. An unrelated question returned HTTP 503 with a no-match message and zero citations.
- **D/offline** passed. Standard launcher restarted with Wi-Fi powered off. Both models, search and Chat passed. Default routes persisted, so a separate run blocked outbound IPv4 and IPv6 for the app and Ollama and limited Chrome to loopback. Both runs passed.
- **D/interruption** passed. Cancelled a local upload to the kit Ollama blob API at 8 MiB. HEAD returned 404 after cancellation. Retry returned 201, then HEAD returned 200. Both model manifests and all layers verified. The synthetic file stayed intact. This covers local transfer recovery only. Online installer cancellation remains untested.
- **D/eject** passed. The kit eject script reported safe removal. The volume disappeared and the original host Ollama listener survived.
- **D/reconnect** passed. After physical reinsertion the APFS volume ID and saved file hashes matched. No unlock was needed. Both models, search and cited chat worked offline without reindexing.
