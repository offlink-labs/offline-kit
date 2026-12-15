# Physical release tests still required

Use the final reviewed archive digest for every result. A newly extracted folder
does not establish a clean host, and a disk image does not establish physical
removal/reconnect. Preserve earlier records with their original hashes.

## Required matrix

| ID | Target | Setup | Historical evidence | Still needed for final candidate |
| --- | --- | --- | --- | --- |
| A | M1, 8 GB, macOS 14.x, APFS SSD | Genuinely clean host | No current clean-M1 candidate evidence | Full ten-check row |
| B | M1, 8 GB, macOS 14.x, APFS USB flash | Genuinely clean host | No current clean-M1 candidate evidence | Full ten-check row |
| C | M5, 24 GB, macOS 26.x, encrypted APFS SSD | Existing Ollama | Earlier artifact passed models/index/search/chat/offline; setup collision, launch, cancellation, eject/reconnect incomplete | Rerun full row on final bytes, explicitly close five historical gaps |
| D | M5, 24 GB, macOS 26.x, APFS USB flash | Existing Ollama | Earlier PR #21 artifact completed ten scoped checks; weekday Chat failures were recorded and later code fixed | Rerun full row on final bytes, including corrected weekday prompts; prior cancellation covered local upload, not online installer |

Historical details: [SSD/USB matrix](../evidence/releases/v0.1.0-alpha.4/pr21/report.md),
[USB final results](../evidence/releases/v0.1.0-alpha.4/m5-usb/M5-USB-final.md),
[earlier RC1 trial plan](../evidence/releases/v0.1.0-alpha.6-rc.1/local-trial/TEST-PLAN.md).
That RC1 trial predates integrated diagnostics and notice corrections.

## Completed corrected-candidate USB evidence

[Corrected candidate report](../evidence/releases/v0.1.0-alpha.6-rc.1/privacy-storage-fix/RESULTS.md)
records source `f53dd349d42f770fe8b882eb46f7881fd7358e03`, archive
`87434d4cefd669a72be27340fb429f223a5973259b3c17e755da30acbae7d810`.
Normal and process-network-denied runs, safe eject and user-performed physical
reconnect passed with unchanged model/index/Chat/source hashes and no reindexing.
The original storage-verb retrieval failure was fixed and retested with the same
fixture. Host-wide network disconnection, fresh sign-in and real model-transfer
cancellation remain distinct gaps. This evidence is historical for any integrated
candidate that includes later shared-branch changes; do not relabel its digest.

## Ten checks per row

1. Clean installation through documented prompts, or existing-runtime coexistence:
   host Ollama on 11434 survives, kit uses 11435, occupied kit port fails safely.
2. Launch after macOS sign-in; default browser opens; exercise configured login.
3. Load Gemma 3 1B and Qwen 2.5 Coder 3B separately; record first response time,
   memory pressure and swap observations.
4. Index a supported synthetic file twice; verify no duplicate results.
5. Find its unique phrase and open the correct source passage.
6. Check grounded Chat against its citation and an unsupported question against
   fabricated citations. Include the three weekday/recurrence phrasings from RC1.
7. Disable all external network paths, restart, and repeat models/search/Chat.
   Restore the original network state afterward.
8. Cancel a model transfer normally and retry; verify existing data survives.
   Record local-upload and online-installer cancellation as separate coverage.
9. Run the kit's eject script; wait for safe removal; confirm unrelated services
   survive. Do not unplug an active working kit.
10. Physically reconnect, unlock encrypted media and relaunch offline; verify
    models, index, source, prior Chat and citations without rebuilding the index.

## Three additional manual gates

- An independent tester completes first setup on a genuinely clean supported Mac.
  This can accompany A/B if independence and clean-host conditions are recorded.
- Disposable unsupported media is rejected before installation or data writes.
- Unexpected-disconnect recovery follows a separately approved fault test plan
  using disposable media. Do not simulate failure on valuable working storage.

## Added feature checks

On the final candidate, create and export a support report with connectivity
disabled. Compare saved JSON to the preview, exclude events, cancel/confirm clear,
verify source/Chat preservation, and check expiry and disconnected/replaced-drive
behavior. Exercise the actual Safari/Chrome download controls if both are claimed.
Confirm map attribution is visible at default and narrow sizes without opening
Sources and licenses, and that local map viewing causes no external requests.

Retest Builder import/queue and reversible Alpha.4 upgrade with disposable data.
Optional translation claims need verified assets, both directions and save/reopen
checks. These checks supplement the policy matrix; they do not replace it.

Record OS point version, CPU/RAM, browser/runtime versions, storage type,
encryption/ownership, free space, date, digest, expected/observed outcome and
evidence link. Omit personal identifiers, volume IDs, private files and credentials.
Allowed hardware deferrals need risk, mitigation, owner role, expiry and explicit
approval; keep the underlying tests open. Privacy/license review cannot be waived.
