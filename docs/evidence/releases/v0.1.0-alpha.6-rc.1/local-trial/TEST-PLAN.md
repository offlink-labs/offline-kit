# Offline Kit · Alpha.6 RC1 physical test plan

**Internal test candidate only.** All configurations use this one archive. Leave the archive unchanged and collect results outside the extracted kit. A rebuilt archive requires a new record.

| Identity | Value |
|---|---|
| Candidate | v0.1.0-alpha.6-rc.1 |
| Source commit | `1ec848cc1b63ddf9f8bb3341d6920a6fcaad784d` |
| Archive | `offline-kit-alpha6-rc1.tar.gz` |
| SHA-256 | `83909716eba3e499396a0da5b981aaf91e24218e2066c4f37304cabb1bac0a3a` |

## Before the trial

1. In this directory run `shasum -a 256 -c offline-kit-alpha6-rc1.tar.gz.sha256`. Stop on any mismatch. Verify the digest above against the supplied record.
2. Use a new empty directory on the selected APFS drive. Leave earlier installations untouched. Extract the archive there and follow `offline-kit/GETTING_STARTED.md`. Setup requires internet. Stage verified optional translation assets before going offline.
3. Keep [acceptance.json](acceptance.json) as the blank baseline. Use one working copy per test series. Record dates, OS, RAM, drive type, encryption, free space, browser, runtime versions and results. Keep private files and identifiers out of the record.

## Physical matrix

| ID | Mac | Storage | Setup |
|---|---|---|---|
| C | M5 24 GB · macOS 26 | Encrypted APFS SSD | Existing Ollama |
| D | M5 24 GB · macOS 26 | APFS USB flash | Existing Ollama |
| A | M1 8 GB · macOS 14 | APFS SSD | Clean host |
| B | M1 8 GB · macOS 14 | APFS USB flash | Clean host |

Use a genuinely clean host state for each clean trial. A new folder alone cannot establish clean setup. Prior PR #21 passes are historical. For every row use the exact expected outcomes in the matrix.

- [ ] Verify setup. On existing hosts confirm the host service survives and a kit port collision fails safely.
- [ ] Launch after login and verify the default browser opens.
- [ ] Load Gemma 3 1B and Qwen 2.5 Coder 3B separately. Record response times and memory pressure.
- [ ] Copy [brindlehaven.txt](brindlehaven.txt) into the test kit's knowledge/docs directory. Index twice and verify the catalog.
- [ ] Find Brindlehaven, open the matching passage and check its contents.
- [ ] Repeat the [Chat questions](chat-replay.json). Expect Tuesday for all three schedule questions and cobalt for the cabinet, with a current citation. The invented hydrofoil must have no invented answer or citation.
- [ ] Disable external connectivity under an approved test window. Restart the kit and repeat model, search and Chat checks. Restore the original network state.
- [ ] Cancel a model transfer normally and retry it. Preserve existing data. Record installer cancellation separately if exercised.
- [ ] Use the kit eject script and wait for safe removal. Check unrelated services.
- [ ] Physically reconnect, unlock if needed and launch offline without reindexing. Recheck the original file, catalog, both models and Chat.

Repeat the [six translation samples](translation-replay.json) in both directions, then save and reopen a result. Check Builder import and queue behavior using a reviewed test selection. Use disposable media for unsupported filesystem rejection and an approved fault plan for disconnect recovery. Never unplug a working drive to simulate a fault.

## Evidence boundaries

The local APFS disk image trial used a synthetic document, local Gemma 3 1B and browser requests limited to loopback. External IPv4 and IPv6 controls were denied for the app and model server. The original Alpha.4 upgrade matched all 1,657 RC1 inventory entries. Rollback restored the original Chat script and preserved a synthetic file. The fresh RC1 extraction passed all five Chat probes and six translation samples including save and reload. The image was detached.

The [inventory](rc-inventory.json) and [source review](source-review.json) cover automated checks. Independent first use, privacy and licensing reviews, exact-commit CI, physical qualification and explicit approval remain pending. Recheck the two build reviews by December 24, 2026 UTC. No release is authorized by this test plan.

The final committed source passed all 1,554 repository tests. The offline handbook check covered 113 local targets with zero browser failures or external HTTP requests.
