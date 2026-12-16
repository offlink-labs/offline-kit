# Pending consolidated acceptance

This record rejects distribution. The review ID is provisional and is not an approval request while mandatory gates remain unresolved. Preparation links do not prove test completion. A/B remain open and excluded from the current work; no waiver is implied. The tag field identifies the intended candidate and does not assert a published tag/asset match.

## v0.1.0-alpha.6-rc.1 · reject

Build `ac164b486af3e47fdd3c5245310e92676191d90e` · SHA-256 `75ed4a3a49f9ea1187b9d616140c6a91fe875f75bdef8c9dd3b812923033a958`

Review ID `5318b63f9978e0373feef2f26d4838723206012b7bc5f0235ac0ee2ce17f77a7`

| Check | Result | Observed | Evidence |
|---|---|---|---|
| tests (ubuntu-24.04) | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49665828748/job/152976491473 |
| tests (macos-15-intel) | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49665828748/job/152976491028 |
| ui | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49665828779/job/152976491054 |
| advisories | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49665828918/job/152976491925 |
| Packaged manual release gate | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49665828710/job/152976490128 |
| author-identity | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49665828900/job/152976491360 |
| release-bundle-verification | success | | https://github.com/offlink-labs/offline-kit/actions/runs/49665828900/job/152976490649 |
| privacy | pass | Exact-artifact technical privacy review passed: 1665 members inspected; no identified private payload or remote diagnostics transport in the reviewed scope. Human distribution approval and licensing remain separate. | https://github.com/offlink-labs/offline-kit/issues/17#issuecomment-7752557002 |
| licenses | deferred | Preparation only; required review or physical test remains pending. No exception approved. | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/review-preparation/LICENSE_DECISION.md |
| clean-first-use | deferred | Preparation only; required review or physical test remains pending. No exception approved. | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/review-preparation/FIRST_USE_HANDOFF.md |
| unsupported-media | deferred | Preparation only; required review or physical test remains pending. No exception approved. | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/review-preparation/MANUAL_CHECKS.md |
| disconnect-recovery | deferred | Preparation only; required review or physical test remains pending. No exception approved. | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/review-preparation/MANUAL_CHECKS.md |
| A/clean | deferred |  |  |
| A/login | deferred |  |  |
| A/models | deferred |  |  |
| A/index | deferred |  |  |
| A/search | deferred |  |  |
| A/chat | deferred |  |  |
| A/offline | deferred |  |  |
| A/interruption | deferred |  |  |
| A/eject | deferred |  |  |
| A/reconnect | deferred |  |  |
| B/clean | deferred |  |  |
| B/login | deferred |  |  |
| B/models | deferred |  |  |
| B/index | deferred |  |  |
| B/search | deferred |  |  |
| B/chat | deferred |  |  |
| B/offline | deferred |  |  |
| B/interruption | deferred |  |  |
| B/eject | deferred |  |  |
| B/reconnect | deferred |  |  |
| C/existing | pass | pass Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/login | pass | pass: user explicitly confirmed full macOS logout/sign-in and automatic Home opening; handoff inventory/startup and live Search/Chat verified Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/models | pass | pass; reconnect Gemma 1.842 s, Qwen 3.660 s, pressure level 1; earlier shared-host warning pressure/swap retained in report. Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/index | pass | pass Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/search | pass | pass: unique Brindlehaven source; matching Tuesday passage opened in user-launched session; unique result verified again after physical reconnect Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/chat | pass | pass: cited answer/hash and no-source refusal Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/offline | pass | pass: latest candidate restarted with Wi-Fi off/VPN disconnected/no IPv4 or IPv6 reachability; both models/Search/citedChat/refusal passed; Wi-Fi restored in13.9s Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/interruption | pass | pass: actual model pull cancellation and successful verified retry Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/eject | pass | pass: latest candidate normal eject script succeeded after closing verified idle cwd-only SolidCraft holders; mount absence confirmed, host Ollama unchanged Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| C/reconnect | pass | pass: physical replug/unlock user-confirmed, same encrypted volume UUID,1665packagedfiles and pre-eject catalog/fixture/model-manifest hashes matched; no reindex; offline restart/models/Search/citedChat/refusal passed Evidence collected from source 9c7029b; identical archive bytes verified against merged source ac164b4. | https://github.com/offlink-labs/offline-kit/blob/c924e20a12f4a01b5471cee874943b091a51ae3f/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-ssd-9c7029b/README.md |
| D/existing | pass | pass: occupied port safely refused; host11434 preserved | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md |
| D/login | pass | pass: user confirmed full logout/sign-in and automatic Home; candidate inventory/startup and live Search passage verified | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md |
| D/models | pass | pass: both models loaded; warning pressure level2 recorded | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md |
| D/index | pass | pass: second scan4unchanged,0errors | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md |
| D/search | pass | pass: unique result and source passage opened | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md |
| D/chat | pass | pass: cited answer/hash and missing-fact refusal | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md |
| D/offline | pass | pass: Wi-Fi off, VPN disconnected, no IPv4/IPv6 routes/reachability and external probes failed; both models/Search/citedChat/refusal passed; Wi-Fi restored17.4s | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md |
| D/interruption | pass | pass: actual45,960,996-byte model pull cancelled before publication; retry/hash/384dimension embedding passed;16existingfiles unchanged | https://github.com/offlink-labs/offline-kit/blob/35e7b4459169a74c0f44d07fca7065dafa2b01d4/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-9c7029b/README.md |
| D/eject | pass | Scoped scripted eject passed: separately authorized verified SolidCraft cwd-only helper was gracefully stopped BEFORE a fresh baseline; unchanged candidate eject_offline.sh --keep-ai-helpers then exited 0 with mount absent and no manual eject/force. Host Ollama and tracked main applications survived. One Chrome renderer exited, cause unknown; user confirmed existing windows/tabs work normally. Raw all-PIDs aggregate scripted_eject_pass remains false; service-level assessment is separate. Earlier manual-retry evidence is preserved. | https://github.com/offlink-labs/offline-kit/blob/db9f31f19a96034f2505de222c084a12951345d2/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-eject-retest-9c7029b/README.md |
| D/reconnect | pass | User confirmed physical replug after successful scripted eject; same USB; all 1665 packaged files and 19 persistent hashes matched before/after functional checks; SQLite quick_check ok, no WAL/SHM, no reindex. Both models, Search/opened passage, cited Chat and unsupported-question refusal passed with trial non-loopback egress denied; host network unchanged. Sandboxed bootstrap ownership-inspection/readiness warning retained; actual endpoints passed. This retest does not repeat host-wide offline qualification; earlier offline evidence remains unchanged. | https://github.com/offlink-labs/offline-kit/blob/db9f31f19a96034f2505de222c084a12951345d2/docs/evidence/releases/v0.1.0-alpha.6-rc.1/m5-usb-eject-retest-9c7029b/README.md |
