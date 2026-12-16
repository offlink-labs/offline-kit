# Alpha.6 RC.1 • M1 supplemental qualification

December 15, 2026 · [Issue #17](https://github.com/offlink-labs/offline-kit/issues/17) · [Release matrix](https://github.com/offlink-labs/offline-kit/blob/ac164b486af3e47fdd3c5245310e92676191d90e/docs/RELEASE_ACCEPTANCE.md)

**Decision remains reject.** These are existing-runtime compatibility results. Both clean macOS 14.x configurations and the independent first-use check remain open. No release policy change, waiver or distribution approval is implied.

## Environment and identity

MacBook Air M1, 8 GB, macOS 27.2.1 build 26B131, arm64. Host Ollama 0.40.21 on 11434 stayed available. Each trial used a private 11435 model service, Python 3.12.16 and Chrome 158.0.8127.108. The 500 GB encrypted APFS SSD had 381.7 GiB free and the 123 GB unencrypted APFS USB flash drive had 92.3 GiB free. Both had ownership disabled and passed the application’s temporary permissions and link probe. Each isolated folder used its own copied runtime, model store and synthetic catalog.

Tested the extracted payload identified by source 9c7029b and the recorded archive SHA-256 `75ed4a3a49f9ea1187b9d616140c6a91fe875f75bdef8c9dd3b812923033a958`. All 1,665 packaged files on each drive matched the staged inventory. Both models’ layer and config digests matched their manifests. The original compressed bytes were unavailable for independent rehashing. A similarly named USB archive hashed to `5761b7ef13dddea6776b95e6289eb7ac561aaa97559cfe921db6ba0818945c70` and was excluded.

## Results on both drives

- Occupied port 11435 stopped startup safely. The host listener was preserved throughout the trials.
- The first index processed four files without errors. The second left all four unchanged. Chrome returned one Brindlehaven match and opened its cobalt cabinet passage.
- Two Chat API requests from the browser verified cobalt and Tuesday against local excerpts, file hashes and current evidence. An absent inventory fact returned HTTP 503 with the no-match message and zero citations. The map view displayed OpenStreetMap and ODbL attribution at 1440 and 390 pixels.
- In a separate store on each drive, a real 45,960,996-byte all-minilm pull was cancelled before publication. Retry verified the model, preserved 16 existing files and produced a 384-dimensional embedding.
- Full offline restarts passed with Wi-Fi off, inactive interface, no connected VPN, failed IPv4 and IPv6 default-route lookups and failed external connection controls. Wi-Fi was restored. macOS returned exit code 0 alongside “not in table” during two preliminary probes. The adjusted check required the route message and corroborating network evidence.
- One supplemental process-restricted USB trial returned a browser fetch error during Chat. The same restricted trial passed on retry. The original cause remains unresolved and the first observations are retained as restricted-first. The ordinary and host-wide offline USB runs passed. The restricted trials launched the servers directly, while normal and Wi-Fi-off trials used the packaged launcher with automatic browser opening suppressed.

## Model response times in seconds

First means after explicit unload. Warm means the next identical short request. These are individual observations with shared OS caches. Times include generation until completion. They do not measure first token latency or sustained throughput.

| Drive | Run | Gemma first | Gemma warm | Qwen first | Qwen warm | Browser checks |
|---|---|---:|---:|---:|---:|---|
| SSD | normal | 3.273 | 0.103 | 8.037 | 0.114 | Pass |
| SSD | restricted | 1.901 | 0.091 | 4.402 | 0.083 | Pass |
| SSD | offline | 2.179 | 0.094 | 4.904 | 0.089 | Pass |
| SSD | reconnect | 2.168 | 0.087 | 4.393 | 0.093 | Pass |
| USB | normal | 0.65 | 0.094 | 9.683 | 0.089 | Pass |
| USB | restricted | 0.665 | 0.093 | 9.446 | 0.092 | Pass |
| USB | offline | 3.951 | 0.096 | 9.425 | 0.09 | Pass |
| USB | reconnect | 3.941 | 0.093 | 9.441 | 0.088 | Pass |

System memory pressure reached warning level 2 during Qwen on both drives. The first SSD trial began at level 2. System swap rose from 492.56 to 1,265.31 MiB during that trial. Pressure returned to normal after unloading Qwen, while swap remained allocated. This is a whole-machine observation. The test did not isolate per-process peak memory. Keep models sequential on this 8 GB host.

## Removal and persistence

- **SSD** The packaged eject script with --keep-ai-helpers reported safe removal. The mount disappeared and the host listener survived. After reconnect the same volume, all package files, catalog, synthetic text and both manifests verified. The Wi-Fi-off relaunch passed without reindexing and Wi-Fi was restored.
- **USB** The packaged eject script with --keep-ai-helpers reported safe removal. The mount disappeared and the host listener survived. After reconnect the same volume, all package files, catalog, synthetic text and both manifests verified. The Wi-Fi-off relaunch passed without reindexing and Wi-Fi was restored.

## Remaining release work

1. Observe a fresh macOS sign-in on each medium. Launch the documented interactive command, confirm Home opens automatically and verify Search and Chat. Earlier runs used automated Chrome.
2. Use separate clean M1 8 GB macOS 14.x targets for A and B, or obtain a reviewed policy amendment before collecting replacement qualification evidence. Reusing this provisioned Mac cannot establish first installation. Preserve the independent first-use, unsupported-media and approved disposable-media disconnect tests.
3. Attach sanitized evidence to issue #17 after authorization. Keep M5 USB eject assessment, licensing, release review and hosted distribution checks separate. The current build reviews expire December 24, 2026 UTC.
