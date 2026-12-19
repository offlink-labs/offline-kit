# Historical target 8 GB M1 acceptance run

These dated M6/M7 results apply only to their recorded revisions and workload.
Use [release acceptance](RELEASE_ACCEPTANCE.md) for new hardware checks and
[specialist measurements](testing.md) for performance and trial procedures.

## M6 browser subset before the full release gate

[Run browser, accessibility and failure-state checks](RELEASE_ACCEPTANCE.md#check-browser-access-and-failure-states).

## Preparation

[Prepare a target-hardware run](RELEASE_ACCEPTANCE.md#prepare-a-target-hardware-run).
The earlier M1 report recorded a Command Line Tools prompt from `make eject`
before the toolkit Makefile ran. The Bash eject entry point avoided that prompt.
The [provisioning record](M7_PROVISIONING.md) preserves the earlier installer evidence;
[tool setup](COMMAND_LINE_TOOLS.md) and [runtime recovery](OFFLINE_REBUILD.md) own current steps.

## Runtime checks while disconnected

[Run disconnected commands and review memory](RELEASE_ACCEPTANCE.md#run-disconnected-commands-and-review-memory).
[Offline Ollama setup](OLLAMA_OFFLINE_SETUP.md) retains its compatibility entry point.

## Result record

| Check | Result / measurement | Evidence location |
| --- | --- | --- |
| M1 chip, 8 GB, macOS version | User confirmed MacBook Air (M1, 2020), Apple M1, 8 GB, Golden Gate 27.2 on 2026-11-13 | [M7 provisioning](M7_PROVISIONING.md) |
| Staged artifact verification | Passed: user reported 13/13 on target M1, 2026-11-14 | M7 provisioning report below |
| Command Line Tools installation; Git and Make | Passed by user report, 2026-11-14; exact tool versions not supplied | M7 provisioning report below |
| Network disconnected; no remote browser requests | Passed by user report, 2026-11-14 | [M7 M1 record](M7_M1_ACCEPTANCE.md) |
| Search and UI preview | Passed by user report | M7 M1 record |
| Cited local answer and unsupported-question refusal | Passed by user report and supplied HTTP diagnostic | M7 M1 record |
| Peak memory, pressure, swap, response times | Captured and reviewed: Search 15 ms, Chat 1.075 s first / 105–150 ms warm; 15 memory samples, pressure normal then warning (no critical), swap +629.13 MiB | [Measured M1 acceptance](M7_M1_ACCEPTANCE.md#quantitative-m1-review--2026-11-14) |
| Disposable mount-loss and recovery | M6 fixture restoration passed; normal physical eject/remount and three checksums passed on M1 | M7 M1 record |
| Fresh Python/frontend offline rebuild | Passed; 13 artifacts verified, 10 UI output files matched | M7 M1 record |
| Actual second-account installation/startup/Chat/restart | Passed, networking disconnected | M7 M1 record |

The development checkout used for the November 2026 implementation is on an
M5 Mac with 24 GB memory. Its local browser and Ollama checks establish
functional behavior only; they cannot fill in this result record.

### Starting browser chat offline

[Use the current launch/runtime instructions](OFFLINE_REBUILD.md#start-ollama).
The earlier launcher used 11434; its behavior is historical, not a current setup
procedure. [Local Chat](ai/local-chat.md) explains grounded refusal and readiness.

## User-reported M1 browser results — 2026-11-12

The user explicitly confirmed that all seven checks from the chat test sequence
passed on the target M1, with Wi-Fi disconnected. These are user-reported results,
not an automated run. macOS was previously reported as 27.2; browser version and
viewport measurements were not supplied.

| Check | Result |
| --- | --- |
| 1. Browse table, filename/type filters, clear filters, pagination | Passed |
| 2. Search, item details, supported text preview | Passed |
| 3. Downloads pack review and cancel confirmation (no online download) | Passed |
| 4. Settings change persists after refresh | Passed |
| 5. Tab/Shift-Tab/Enter navigation, visible focus, reachable controls | Passed |
| 6. 200% browser zoom and narrow window | Passed |
| 7. VoiceOver labels and navigation | Passed |

Local chat was not tested successfully: Ollama was missing or undiscoverable on
the M1. These seven checks do not establish Reduce Motion/Increase Contrast,
chat browser-storage inspection, all failure-state scenarios, memory pressure,
or M7 clean-rebuild/recovery acceptance. Those remain separate evidence gaps.
See [offline Ollama setup](OLLAMA_OFFLINE_SETUP.md) for the next steps.

The user deferred the M1 Ollama retest and authorized continuing on the M5. The live synthetic chat and refusal checks passed there; see the live follow-up in `ui/M6_ACCEPTANCE.md`. These do not close the M1 chat gate.

## Subsequent M1 chat report — 2026-11-12

The user later reported that AI chat generally works on the M1. The screenshot
shows `Model ready: gemma3:1b`, a saved answer with one local citation, and a
no-matching-content message for a completely irrelevant question. The supplied
Terminal log shows toolkit Ollama started with the SSD model store, the UI bound
to `127.0.0.1:8011`, several `POST /api/chat` responses of HTTP 200, and one
HTTP 503 corresponding to the unsupported question. This is the intended
grounded refusal, not an Ollama startup failure. A `GET /api/items/5/preview`
returned HTTP 413 because that file exceeded the preview size limit; it is a
separate bounded-preview behavior.

The user subsequently confirmed that the M1 was disconnected from the internet
during this run and that a successful answer was supported by its cited source.
The user also reported that native Reduce Motion and Increase Contrast and
browser storage/network inspection after chat passed. These are user-reported
checks; screenshots or measurement logs were not supplied. The user confirmed
that missing model/catalog/app/SSD and canceled/failed job scenarios were not
exercised on the M1. Temporary-root tests cover them, but the target-hardware
failure-state check remains open. Answer time and memory pressure were not
reported and remain part of the M7 hardware gate. No private chat text or source
content from the screenshot is reproduced here.

## Redesigned UI report and Ollama setup follow-up — 2026-11-13

The user reported Home, Search, Library, Download and general Settings controls
working on the M1. Chat failed: Settings showed “Local runtime unavailable” and
Chat requested that the configured service be started. Running bootstrap reported
Ollama missing; the user confirmed `/Applications/Ollama.app` was absent and the
SSD installer was still a ZIP. This is a failed post-redesign Chat check, not an
inference-quality or missing-model finding. It does not establish a new pass for
native accessibility, privacy, disconnected networking or failure recovery.

The launcher now offers verified staged installation automatically with one
confirmation. Development fixture and real temporary-install/inference checks
passed on the M5, as recorded in [offline setup](OLLAMA_OFFLINE_SETUP.md).
The installation/readiness/offline Chat retest subsequently passed; see the
result record below. Repeat startup subsequently passed; see the recovery report below.

## Post-redesign M1 validation passed — 2026-11-13

The user reported: “The M1 validation passed. Ollama installed automatically,
Settings shows the runtime available, and Chat works offline with citations.”
This is user-reported target-M1 evidence, distinct from the automated tests and
live M5 checks. No private prompts, answers or source contents are recorded.

| Check | Result / evidence |
| --- | --- |
| Automated staged Ollama installation | Passed — user confirmed automatic installation on the M1 |
| Settings runtime readiness | Passed — user confirmed runtime available |
| Offline Chat with citations | Passed — user confirmed cited Chat works offline |
| Home, Search, Library, Download and general Settings | Passed in the preceding post-redesign user report |

The missing-Ollama blocker is resolved, and all six tabs now have user-reported
normal-use passes. The latest report did not supply macOS/browser versions,
measurements, or separate results for unsupported-question refusal, repeat
startup/shutdown, native accessibility, browser storage/network inspection, or
disposable failure/recovery scenarios. Historical passes remain recorded above;
unreported post-redesign checks are not newly marked passed. Remaining M6 gates
are tracked in [M6 acceptance](ui/M6_ACCEPTANCE.md). Full rebuild, memory-pressure
and release-recovery acceptance remain in M7.


## Post-redesign accessibility, privacy and recovery passed — 2026-11-13

User-reported checks on the M1 in Safari, following the guided fixture and
real-service procedures. macOS and Safari version numbers were not supplied.
The user reported no failures; no private chat content is reproduced here.

| Check | Result |
| --- | --- |
| Keyboard navigation; 200% zoom and narrow window | Passed |
| VoiceOver; Reduce Motion and Increase Contrast | Passed |
| Application requests remain on localhost | Passed |
| Chat and conversations response headers | Passed: both `Cache-Control: no-store` |
| Local Storage, Session Storage, IndexedDB, Cache Storage | Passed: all four read-only counts were zero after fixture Chat |
| Unsupported-question refusal; cited Chat after refusal | Passed with real Ollama |
| Stopped service reported unavailable; Search/Library still work | Passed |
| Restart restores cited Chat without reinstall; repeat start reuses service | Passed |
| Canceled Reference fixture job | Passed |
| Deliberately failed Maps fixture job and retry | Passed |
| Missing Kiwix app in the disposable fixture | Passed |

The jobs and missing-app observations used simulated jobs/app paths on port 8020.
They do not claim a real download or app uninstall. A stopped service does not
establish the missing-model case. The subsequent report below closes the three
missing model/catalog/temporary-root observations, including restoration, using
the [recovery fixture procedure](ui/M6_RECOVERY_CHECKS.md). Physical disk removal,
memory measurements and full rebuild/recovery remain separate M7 evidence.


## Final M6 disposable recovery results — 2026-11-13

The user confirmed: “All three recovery scenarios passed on the M1, including
restoration.” This is user-reported target-M1 evidence from the disposable
recovery fixture, separate from the development-M5 automated checks.

| Scenario | Failure-state observation | Restoration |
| --- | --- | --- |
| Missing model with simulated service available | Passed | Passed |
| Missing temporary catalog | Passed | Passed |
| Missing temporary SSD root | Passed | Passed |

These results close the remaining M6 target-M1 validation checks. Implementation,
visual acceptance, accessibility/privacy, normal offline use, real-service
recovery and disposable failure/restoration validation are complete. Final code
review passed and PR #24 merged; M6 is complete.

The root-loss scenario renamed a temporary directory; it did not physically
unmount the SSD. No physical-remount, replacement-disk, clean-rebuild,
memory-pressure, backup/restore or release-validation claim is added. Those
remain M7 scope. Exact macOS/Safari versions and measured timings were not
provided; no values are inferred from the development machine.


## M7 preparation evidence — development host only

The [disposable offline rebuild rehearsal](M7_OFFLINE_REHEARSAL.md) passed on the
M5 using reconstructed Python/frontend and staged Ollama with copied model data.
This prepares the M1 procedure and fixes the empty-cache Python reconstruction
sequence. It does not fill the target-M1 installation, disconnected release,
performance, physical-remount or backup/restore rows above.


## M7 backup/restore preparation — development host only

The [separate encrypted backup and restore validation](M7_BACKUP_RESTORE.md)
passed on the M5, including a restored-only catalog rebuild and unchanged
production data. It covers the current project/configuration metadata selection,
not a replacement-disk or M1 hardware recovery run.


## M7 portability/recovery preparation — development host only

The [portability/recovery checks](M7_PORTABILITY_RECOVERY.md) passed on the M5:
alternate paths, two simulated user homes, mount-loss fixtures, and real APFS
disk-image ejection/remount with catalog verification. All 226 regression tests
passed. The physical OFFLINE-KIT SSD was not unmounted, and no actual alternate
macOS login was used. Keep the physical-remount, actual account-permissions,
M1 installation and performance gates open; this evidence does not replace them.


## M7 release-hardening preparation — development host only

The [release-hardening candidate](M7_RELEASE_HARDENING.md) adds locally validated
strict CI, security fixes, AGPL-3.0-only/private release notes, dependency/license
checks and synthetic cross-version rollback. Node/npm build inputs are now
22.23.5/11.21.2 and the optional PDF adapter is pypdf 7.1.0. Updated M1 provisioning
still verifies 13/13 artifacts from the development Mac. None of this records
host-tool installation on the M1, actual alternate-user permissions, physical
SSD recovery or final hardware measurements. Those hardware gates remain open.
Subsequent [hosted CI validation](M7_HOSTED_CI.md) passed Linux/macOS tests,
rollback, frontend and advisory checks in private PR #25, including a fix for
GNU Make path resolution on Linux. Recheck the dated npm applicability policy
before a new build.


## M7 target-M1 provisioning report — 2026-11-14

The user confirmed successful Command Line Tools installation, **13/13 inventory
verification**, and working Git and Make on the M1. Earlier, `xcode-select -p`
failed and `/Library/Developer/CommandLineTools` was absent. The user followed
the staged CLT installation guidance; this closes that target-M1 blocker.

This is user-reported evidence. Exact installed package receipt, Git/Make/Safari
versions and command output were not supplied, and are not inferred from the
M5. The report does not independently confirm network-disconnection details.
The new readiness helper has fixture and development-host validation; it was
not the helper used for the user's earlier installation.

This was the provisioning-only report. The subsequent
[M7 M1 acceptance record](M7_M1_ACCEPTANCE.md) closes offline reconstruction,
functional runtime, actual second-account and physical-remount checks by user
report. The subsequent [quantitative M1 review](M7_M1_ACCEPTANCE.md#quantitative-m1-review--2026-11-14)
closes the measurement gate with warning pressure and swap growth explicitly
retained. M7 acceptance is complete for the recorded workload; no broad performance
guarantee or published release is claimed.
