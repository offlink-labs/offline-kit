# M5 APFS USB rerun — storage inflection fix

The original cabinet retrieval failure is resolved. Normal, outbound-denied and post-physical-reconnect software runs passed on the rebuilt candidate. Normal safe eject succeeded after explicitly approved cleanup of verified directory-only SolidCraft background helpers. The user physically unplugged and reconnected the USB. Integrity checks passed before relaunch without reindexing. No full hardware-matrix or release approval is claimed.

Source commit: `f53dd34` (neutral agent author/committer). Archive SHA-256: `87434d4cefd669a72be27340fb429f223a5973259b3c17e755da30acbae7d810`.

Only `scripts/ai.py` differs inside the archive from the original failed candidate. All 1,665 extracted archive files remained unchanged after testing. The original candidate, fixture and failure evidence remain intact. The synthetic fixture is byte-identical across trials.

## Change and automated validation

Added the bounded `store/stores/stored/storing` word family to the existing retrieval expansion table. Every significant query constraint remains required; no prefix matching, dropped qualifiers or source-specific exception was added.

Four regression tests cover the exact failed fixture/question, all 16 directional word-form combinations, qualifier/negation preservation before model inference, and rejection of storehouse/restored/storage. Positive cases failed before the change and passed afterward. All 1,576 tests passed. Bash syntax, make plan, starter content plan and diff checks passed. Independent review found no blocking issues.

The guarded offline build passed. The refreshed OSV audit passed with zero advisory matches and zero blockers, using the unchanged verified online build inputs and newly verified offline build. An initial audit invocation lacked pinned Node in PATH and was incomplete; the corrected invocation passed. Packaging verified the offline handbook's four chapters, search and 113 local targets with no external requests or browser failures. Archive verification found zero local-path review findings. No license, privacy or UI assets changed in this fix.

## Actual USB observations

Apple M5, 24 GiB, macOS 26.4.1; external unencrypted APFS USB. Chrome 159.0.8154.59, Ollama 0.40.21. Fresh isolated candidate folder using checksum-verified existing model weights and a cloned local Python environment. No network model/runtime download or clean-host claim.

| Check | Result |
| --- | --- |
| Runtime coexistence/collision | Passed: host Ollama on 11434 preserved; kit used 11435; occupied kit port refused safely |
| Normal script startup | Passed in 2.25 seconds; used documented browser URL; fresh OS sign-in/default browser auto-open not tested |
| Separate model responses | Normal: Gemma 3 1B 2.579 s, Qwen 2.5 Coder 3B 5.904 s. Restricted: 0.572 s / 5.658 s. OS caches not flushed |
| Memory | Warning pressure (level 2) before/after measured loads; substantial pre-existing swap. This is not an idle-host benchmark |
| Repeat indexing | Four records, second scan zero new/modified, four unchanged, zero errors |
| Search/source opening | One unique result; matching-passage dialog opened through UI; expected source text verified |
| Cabinet Chat | Passed unchanged question: cobalt, correct source excerpt and current SHA-256 citation |
| Weekday Chat | All three recurrence phrasings passed with Tuesday and verified current citations |
| Unsupported Chat | Refused with no fabricated citations |
| Restricted restart | Fresh app/model processes denied outbound IPv4/IPv6; denial controls passed. Chrome permitted loopback only; no external requests or page errors. Host Wi-Fi unchanged |
| Diagnostics | Real preview/export JSON equality, event exclusion, clear/cancel, source/search and saved conversation preservation passed in both phases |
| Diagnostic invalidation | Clock expiry and stale launcher context passed as explicitly simulated tests |
| Map attribution | OSM credit and direct ODbL link visible at desktop and 390px width; no horizontal overflow |
| Transfer cancel/retry | Interrupted synthetic 16 MiB local blob upload at 8 MiB; retry SHA-256 verified; source/model manifests preserved. Not an online installer cancellation test |
| Safe eject | Passed after user-approved normal termination of verified SolidCraft directory-only helpers. Normal eject succeeded; no forced unmount; host Ollama preserved |
| Physical reconnect | Passed: same volume; source/catalog/saved Chat/model manifests unchanged before launch; all 1,665 archive files and 12 model blobs verified. No reindex. Both models, source opening, all Chat/citation, diagnostics and map checks repeated under outbound denial |

Normal, outbound-denied and post-reconnect phases passed every assertion in `browser_checks.py`. Post-reconnect model response times were 0.591 s / 1.896 s; caches were not flushed. Twelve conversations were preserved across the post-reconnect diagnostics check (including eight from before physical removal and four created by that run). Network restriction is process-level, not a host-wide all-interface disconnect. The required clean M1 SSD/USB, encrypted M5 SSD, independent setup, disposable unsupported-media and fault-recovery gates remain separate. The candidate is not yet cleared for release.

## Evidence

`normal-results.json`, `restricted-results.json`, `collision.json`, `transfer.json`, `index-1.log`, `index-2.log`, `archive-diff.json`, the recorded build/audit/test results above record the observations. `reconnect-integrity.json`, `reconnect-results.json` and `eject-result.json` record completed physical reconnect verification. The USB was left mounted; only the owned test services were stopped, and host Ollama was preserved.
