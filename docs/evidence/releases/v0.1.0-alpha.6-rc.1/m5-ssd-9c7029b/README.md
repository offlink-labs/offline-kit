# M5 encrypted SSD acceptance — issue #17

All ten configuration C checks passed on 2026-12-15 for source `9c7029b5814336cd9779b5cadaf735401441e656`, archive SHA-256 `75ed4a3a49f9ea1187b9d616140c6a91fe875f75bdef8c9dd3b812923033a958`. This is evidence for those exact tested bytes, not a new application build or release approval.

The host was an M5 Mac with 24 GB memory and macOS 26.4.1. The 500 GB external SSD was encrypted APFS. The trial used an isolated folder and existing locally copied runtime/model assets; this does not establish clean-host installation. Existing data was preserved. All 1,665 packaged files matched the candidate inventory.

`acceptance.json` records the ten results. `measurements.json` contains the observations and timings. `source-evidence-sha256.json` identifies the local raw records from which the sanitized evidence was prepared; raw logs and device identifiers remain local. `SHA256SUMS` covers the committed evidence files.

## Observed results

- Existing host Ollama survived setup and shutdown; the kit used its separate port. A deliberately occupied kit port was rejected safely.
- The user confirmed full macOS logout/sign-in and automatic default-browser opening to Home. The handoff verified the package and logged successful startup. Automated Search and four Chat prompts subsequently passed against that user-launched server.
- Both supported models returned responses. The final offline reconnect run measured 1.842 seconds for Gemma and 3.660 seconds for Qwen, both at memory-pressure level 1. Earlier shared-host measurements at warning pressure are retained separately.
- Indexing the synthetic fixture twice produced ten unchanged entries on the second scan, with zero errors. Search found the single source and opened its Tuesday passage. Chat returned the correct facts/local references and refused a missing fact without fabricated citations.
- Offline restart passed with Wi-Fi off, VPN disconnected, no IPv4/IPv6 network states/default routes, and failed external connection controls. Wi-Fi was restored automatically after 13.9 seconds.
- A real official `all-minilm:22m` model pull (45,960,996 bytes) was cancelled with SIGINT after 4,292,608 allocated bytes, before model publication. One retry completed. Publisher layers, provenance and model digests verified; a 384-dimensional embedding succeeded; 17 existing model-store files were unchanged. The separate test store is not part of the release artifact.
- The candidate's `eject_offline.sh --keep-ai-helpers` completed ordinary safe eject. Initial refusal from idle SolidCraft directory holders was resolved by closing those specific helpers; no force-eject was used. The unrelated host service survived.
- The user physically reconnected and unlocked the SSD. Volume identity, catalog, fixture, model manifests and all packaged files matched. Offline restart passed without reindexing.
- Diagnostics preview/export, exclusion, clear/cancel, expiry, error/retry and stale-workspace protections also passed.

## Validation and limits

Commands used in the isolated trial included `make index` twice, the documented `bash scripts/serve_ui_offline.sh`, normal `bash scripts/eject_offline.sh --keep-ai-helpers`, and bounded browser/model/network harnesses. Model transfer used the installed Ollama CLI, normal SIGINT cancellation and one retry. The model manifest came from the [official Ollama registry](https://ollama.com/library/all-minilm:22m).

User-reported sign-in/browser and physical actions are distinguished from automated observations in the measurements. Older USB and SSD artifacts are not relabeled. M1/USB qualification and independent release approvals remain separate. This evidence commit changes documentation only; acceptance approval remains unset.
