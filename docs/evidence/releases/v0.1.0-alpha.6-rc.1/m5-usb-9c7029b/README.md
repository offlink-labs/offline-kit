# M5 USB acceptance evidence

Observed on 2026-12-15 for issue #17, configuration D: M5 / 24 GB / macOS 26.4.1 / APFS USB / existing runtime. This is not clean-install evidence.

Tested source: `9c7029b5814336cd9779b5cadaf735401441e656`.
Archive SHA-256: `75ed4a3a49f9ea1187b9d616140c6a91fe875f75bdef8c9dd3b812923033a958`.
The unchanged archive also matches the reviewed source subset at merged release `ac164b486af3e47fdd3c5245310e92676191d90e`.

Nine checks passed; safe removal was observed with a manual retry and D/eject policy assessment remains pending. All ten checks have recorded observations in [acceptance.json](acceptance.json). Fresh macOS logout/sign-in and physical reconnection were confirmed by the user; package, startup, service, persistence and offline behavior were checked independently. All 1,665 packaged files remained unchanged. Existing installations and model stores were preserved.

Safe eject has a limitation: the candidate script stopped trial services, but a respawning unrelated SolidCraft directory holder blocked removal. After authorized termination of that holder, normal macOS eject succeeded without force. Treat this as safe removal with a documented manual retry, not proof of unattended eject-script success. The final reviewer must assess this limitation against D/eject; no exception or distribution approval is granted here.

[Measurements](measurements.json) include both models, offline restart, actual model-transfer cancellation/retry, and persistence verification without reindexing. Shared-host memory pressure was warning level 2 online and level 1 at the offline reconnect check. Model response content and private paths/device identifiers are omitted. Raw local evidence is preserved; [source hashes](source-evidence-sha256.json) bind the selected originals without publishing them.

Wi-Fi was restored, trial services were stopped, and the existing host runtime survived. The USB remained mounted after reconnect. These observations do not authorize publication or qualify other hardware. Final acceptance remains incomplete and approval unset.
