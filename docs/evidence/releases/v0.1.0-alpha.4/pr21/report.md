## v0.1.0-alpha.4 · reject

Build `0b271f248d89a2ce21018fc268c70d7da7483a06` · SHA-256 `89670a6ba26cca14993ecb0497a64747bbbabb27d16acc7e6798eb93d5f7e151`

Review ID `fbde24cf7e5dafd101e2c8bc28f1c1e82e3bdf8314f4bcd8e6a6bbe4429ee7ef`

| Check | Result | Observed | Evidence |
|---|---|---|---|
| tests (ubuntu-24.04) | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49443469311/job/152198498677 |
| tests (macos-15-intel) | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49443469311/job/152198499119 |
| ui | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49443469456/job/152198499657 |
| advisories | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49443469186/job/152198498315 |
| Packaged manual release gate | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49443469308/job/152198498614 |
| author-identity | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49443469274/job/152198498388 |
| release-bundle-verification | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49443469274/job/152198498711 |
| privacy | deferred | No completed review or test evidence for this exact archive. | README.md |
| licenses | deferred | No completed review or test evidence for this exact archive. | README.md |
| clean-first-use | deferred | No completed review or test evidence for this exact archive. | README.md |
| unsupported-media | deferred | No completed review or test evidence for this exact archive. | README.md |
| disconnect-recovery | deferred | No completed review or test evidence for this exact archive. | README.md |
| A/clean | deferred | No clean M1 trial for this candidate. | README.md |
| A/login | deferred | No clean M1 trial for this candidate. | README.md |
| A/models | deferred | No clean M1 trial for this candidate. | README.md |
| A/index | deferred | No clean M1 trial for this candidate. | README.md |
| A/search | deferred | No clean M1 trial for this candidate. | README.md |
| A/chat | deferred | No clean M1 trial for this candidate. | README.md |
| A/offline | deferred | No clean M1 trial for this candidate. | README.md |
| A/interruption | deferred | No clean M1 trial for this candidate. | README.md |
| A/eject | deferred | No clean M1 trial for this candidate. | README.md |
| A/reconnect | deferred | No clean M1 trial for this candidate. | README.md |
| B/clean | deferred | No clean M1 trial for this candidate. | README.md |
| B/login | deferred | No clean M1 trial for this candidate. | README.md |
| B/models | deferred | No clean M1 trial for this candidate. | README.md |
| B/index | deferred | No clean M1 trial for this candidate. | README.md |
| B/search | deferred | No clean M1 trial for this candidate. | README.md |
| B/chat | deferred | No clean M1 trial for this candidate. | README.md |
| B/offline | deferred | No clean M1 trial for this candidate. | README.md |
| B/interruption | deferred | No clean M1 trial for this candidate. | README.md |
| B/eject | deferred | No clean M1 trial for this candidate. | README.md |
| B/reconnect | deferred | No clean M1 trial for this candidate. | README.md |
| C/existing | deferred | Host Ollama survived kit startup and shutdown. No retained SSD port-collision result. | ssd/m5-cycle.log |
| C/login | deferred | Chrome reached the local UI on the signed-in Mac. Automatic browser opening was not independently captured. | ssd/m5-online.json |
| C/models | pass | Separate Wi-Fi-off replies took 2.090 s for Gemma and 4.156 s for Qwen. Pressure readings were 1 and 2. | ssd/m5-wifi-off.json |
| C/index | pass | Four files indexed. Four unchanged on repeat, no errors. Catalog verified. | ssd/m5-index2.log |
| C/search | pass | Unique Brindlehaven search result matched the cited document and support excerpt. | ssd/m5-online.json |
| C/chat | pass | Cobalt cabinet answer and citation verified. Unsupported question produced HTTP 503 and no citations. | ssd/m5-restricted.json |
| C/offline | pass | Wi-Fi-off restart and a separate outbound-denied run passed both models, search and cited Chat. Default routes persisted during Wi-Fi-off. | ssd/m5-restricted.json |
| C/interruption | deferred | No retained SSD cancellation and retry evidence. USB transfer evidence is separate. | README.md |
| C/eject | deferred | Prior SSD ejection reported. No retained SSD script output and service check for this step. | README.md |
| C/reconnect | deferred | No physical SSD reconnect and unlock evidence. A software relaunch is insufficient. | README.md |
| D/existing | pass | Occupied kit port refused startup. Host Ollama on 11434 retained its original PID before, during and after kit use on 11435. | ../m5-usb/M5-USB-final.json |
| D/login | pass | Default launcher opened the local app directly in a new Chrome session on a signed-in Mac. No logout or optional login configuration exercised. | ../m5-usb/M5-USB-final.json |
| D/models | pass | Gemma 3 1B and Qwen 2.5 Coder 3B answered after separate unloads and reloads in all three runs. | ../m5-usb/M5-USB-final.json |
| D/index | pass | Four documents indexed. Second run recorded four unchanged, zero new, zero deleted and zero errors. Catalog verification passed before and after testing. | ../m5-usb/M5-USB-final.json |
| D/search | pass | Browser search for Brindlehaven found exactly one matching document, knowledge/docs/brindlehaven.txt. | ../m5-usb/M5-USB-final.json |
| D/chat | pass | The browser session sent a question through the Chat API. The answer identified the cobalt cabinet. The citation matched the file, excerpt, SHA-256 and current evidence endpoint. An unrelated question returned HTTP 503 with a no-match message and zero citations. | ../m5-usb/M5-USB-final.json |
| D/offline | pass | Standard launcher restarted with Wi-Fi powered off. Both models, search and Chat passed. Default routes persisted, so a separate run blocked outbound IPv4 and IPv6 for the app and Ollama and limited Chrome to loopback. Both runs passed. | ../m5-usb/M5-USB-final.json |
| D/interruption | pass | Cancelled a local upload to the kit Ollama blob API at 8 MiB. HEAD returned 404 after cancellation. Retry returned 201, then HEAD returned 200. Both model manifests and all layers verified. The synthetic file stayed intact. This covers local transfer recovery only. Online installer cancellation remains untested. | ../m5-usb/M5-USB-final.json |
| D/eject | pass | The kit eject script reported safe removal. The volume disappeared and the original host Ollama listener survived. | ../m5-usb/M5-USB-final.json |
| D/reconnect | pass | After physical reinsertion the APFS volume ID and saved file hashes matched. No unlock was needed. Both models, search and cited chat worked offline without reindexing. | ../m5-usb/M5-USB-final.json |
