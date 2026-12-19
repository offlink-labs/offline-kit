# Physical release trial evidence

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

Follow [the release acceptance checklist](../RELEASE_ACCEPTANCE.md#run-the-physical-checks)
for the final candidate. Earlier results above do not close a new candidate's gates.

## Three additional manual gates

Independent clean first use, unsupported-media rejection and approved disposable
fault testing are maintained in [release acceptance](../RELEASE_ACCEPTANCE.md#run-the-physical-checks).

## Added feature checks

The same checklist covers diagnostics, attribution, Builder, upgrade and
translation. Record observations and allowed deferrals using the
[acceptance record procedure](../RELEASE_ACCEPTANCE.md#collect-and-review).
