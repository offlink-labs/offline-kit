# Software release acceptance

[Check the current candidate and recorded decision](RELEASE_STATUS.md). Its roadmap links show where to find tests and evidence; open gates remain open.

Review each kit archive against its own digest and acceptance record. [Alpha.4 review](evidence/releases/v0.1.0-alpha.4/README.md) is the first blocked example. This implements the software gate for [#17](https://github.com/offlink-labs/offline-kit/issues/17). Keep [#16](https://github.com/offlink-labs/offline-kit/issues/16) open until the tested release has an explicit distribution decision.

A published archive can still be blocked. Treat it as a candidate until its exact
bytes have an approved record and a successful hosted distribution check. The
check itself does not publish or promote the archive.

## Qualification scope

The software target is Apple Silicon on macOS 14 or later, using writable external APFS with working ownership, private permissions and links. Initial setup requires internet. The qualification sample below does not establish every intervening OS, chip, memory or storage combination. Report all gaps. Change [policy](../config/release-acceptance.json) before collecting results for additional targets. Treat native installers and standalone content packages as unqualified until they have format-specific verification. This verifier accepts only named kit tar.gz archives with corresponding source and release notes.

| ID | Mac | macOS | External storage | Setup |
|---|---|---|---|---|
| A | M1 8 GB | 14.x | APFS SSD | Clean |
| B | M1 8 GB | 14.x | APFS USB flash | Clean |
| C | M5 24 GB | 26.x | Encrypted APFS SSD | Existing Ollama |
| D | M5 24 GB | 26.x | APFS USB flash | Existing Ollama |

Use a clean supported host for A and B. A new folder alone cannot establish a clean install. Use separate disposable media and synthetic data. Never erase a working kit or unplug active storage to simulate a fault. For each row follow [first run](onboarding/FIRST_RUN_CHECKLIST.md) and the exact expected results in the generated record. Record OS point version, machine configuration, browser, runtime, storage, encryption, free space and date. Include measured model timings and observed memory pressure. Keep credentials, serials, private files, chat history and personal identifiers out of evidence.

## Run the physical checks

Use the final candidate for every row. A new extraction does not prove a clean
host; a disk image does not prove physical removal and reconnect.

1. Follow the setup prompts. For existing-runtime rows, confirm host Ollama on
   11434 survives, the kit uses 11435, and an occupied kit port stops setup safely.
2. Launch after macOS sign-in. Check that the default browser opens and exercise
   the configured login method.
3. Load `gemma3:1b` and `qwen2.5-coder:3b` separately. Record first-response time,
   memory pressure and swap. A killed process or unusable sustained swapping
   fails the target-hardware run; do not invent a timing threshold afterward.
4. Index a supported synthetic file twice. Check for duplicate results.
5. Search for its unique phrase and open the matching source passage.
6. Check a grounded answer against its citation and an unsupported question for
   fabricated citations. Include the weekday/recurrence prompts in the
   [RC1 trial plan](evidence/releases/v0.1.0-alpha.6-rc.1/local-trial/TEST-PLAN.md).
7. Disable Wi-Fi, Ethernet, VPN and tethering. Restart and repeat models, Search
   and Chat. Check browser requests stay local; restore network settings afterward.
8. Cancel a model transfer and retry. Check existing data survives. Record local
   upload and online installer cancellation separately.
9. Use the kit's eject script and wait for “Safe to unplug.” Confirm unrelated
   services survive. Never unplug an active working kit.
10. Reconnect the physical media, unlock it if encrypted and relaunch offline.
    Verify the prior models, index, source, Chat and citations without reindexing.

Three additional gates cover independent first use on a genuinely clean Mac,
unsupported disposable media rejected before writes, and unexpected-disconnect
recovery under a separately approved disposable-media fault plan. A/B can cover
independent first use when the tester and clean-host conditions are recorded.

Check features added after the historical trials: create a support report while
disconnected, compare exported JSON with its preview, exclude events, cancel and
confirm clearing, and verify source/Chat preservation, expiry and replaced-drive
behavior. Test Safari and Chrome download controls when both are claimed. Check
map attribution at default and narrow widths without opening Sources and licenses;
local map viewing must make no external requests. Retest Builder import/queue and
[reversible upgrade](releases/v0.1.0-alpha.5.md) on disposable data. Translation
claims need verified assets, both directions and save/reopen checks.

Use [specialist checks](testing.md) for M1 measurement, repeated trial days and
source evaluation. The [historical M1 record](TARGET_M1_ACCEPTANCE.reference.md)
and [physical trial evidence](reviews/PHYSICAL_RELEASE_TESTS.md) retain their
original hashes, observations and open gaps. Another Mac's results or a synthetic
evaluation score cannot qualify the intended M1 or a new release digest.

## Prepare a target-hardware run

Confirm the actual chip and memory, then record macOS, Python, Node, npm, Ollama
and browser versions without device identifiers. Use the target's actual mount
path and OS version. Follow [runtime inventory and rebuild](OFFLINE_REBUILD.md)
with compatible staged tools; missing or unauthenticated artifacts fail the clean
rebuild gate even when the host already has working tools. Run the developer-tools
readiness check before Git or Make. The old CLT 26.6 record applies only to
macOS 26.2–26.x; it cannot provision the historical macOS 27.2 M1.

Use the reviewed SSD-local model and configured loopback service. Record the actual
ports, preserve unrelated processes, and disconnect Wi-Fi, Ethernet, VPN and
cellular tethering. Record how you checked disconnection. Do not probe an external
URL or silently reconnect for dependency resolution.

## Check browser access and failure states

Use disposable fixtures or reviewed local content on the intended hardware.
Record browser/macOS versions, viewport and pass/fail observations.

1. Set real browser zoom to 200%. At desktop and narrow widths, search, inspect
   provenance/preview, visit every view and check Settings. Controls must remain
   reachable, text unclipped and the page free of horizontal scrolling.
2. With VoiceOver, navigate headings and landmarks. Operate Search, selection,
   filters, Chat, memory settings, jobs and native confirmations by keyboard.
   Check status/error announcements and focus after each action.
3. Enable Reduce Motion and Increase Contrast. Check controls, keyboard focus and
   statuses. After fixture Chat, inspect Local Storage, Session Storage, IndexedDB,
   Cache Storage and network requests: prompts/answers must not enter browser
   storage and application requests must stay on loopback.
4. Exercise missing model, catalog, app and workspace states and canceled/failed
   jobs on disposable data. Confirm unchanged sources and successful restoration.

A browser/accessibility pass does not establish clean rebuild or physical recovery.
Attach observations to the exact candidate record; the [M6 record](ui/M6_ACCEPTANCE.md)
retains earlier checks without qualifying the new bytes.

## Run disconnected commands and review memory

From the prepared checkout, record exit codes and elapsed times:

```sh
make index-verify
make search Q=offline
make semantic-status
make offline-test
make ui-serve UI_PORT=8011
```

Open the printed loopback address, search, preview an item and inspect its source,
version and license. Check for remote asset/API requests, then stop the UI server.
Ask a cited `make ask Q='...'` question supported by the reviewed source and verify
its citation. Record refusal of an unsupported question. `make ai-evaluate` needs
its documented synthetic fixture or reviewed equivalent; results from an arbitrary
catalog do not measure model quality or hardware readiness.

Record UI/browser/Ollama peak process memory, system memory pressure and swap
before/after search and inference. Sustained critical pressure, a killed model or
browser, or swapping that makes the workflow unusable fails the hardware gate.
RSS alone understates unified memory; keep system observations and actual timings.
Do not set a timing cutoff after seeing the result.

Unexpected workspace loss must fail closed and recover without data loss after
restoration. Exercise it only under the separately approved disposable-media fault
plan; never disconnect valuable active storage or a backup. Fake-mount tests do
not establish physical reconnect behavior. For routine shutdown use the
[Bash eject procedure](../GETTING_STARTED.md#safe-shutdown-and-removal), wait for
“Safe to unplug,” and retain the original drive until recovery checks pass.

## Collect and review

Run from the repository root with Python 3.12 or 3.13, Bash and Git. Use a trusted checkout with the candidate commit available locally and the same pinned map overview. The separate Makefile preserves the main Makefile hash covered by the build review. Example for a fresh review of the published Alpha.4 archive and adjacent checksum in the current directory, using the recorded check snapshot for replay only.

```sh
export TAG=v0.1.0-alpha.4
export BUILD_SHA=9e4ee54df77c12d867cca53679ab39e86aeee227
export ARCHIVE="$PWD/offline-kit-alpha4.tar.gz"
export CHECK_RUNS="docs/evidence/releases/$TAG/check-runs.json"
export RECORD="$(mktemp -d)/acceptance.json"
make -f Makefile.acceptance release-acceptance
make -f Makefile.acceptance release-acceptance-report
make -f Makefile.acceptance release-acceptance-verify
```

Collection creates a new JSON record exclusively. A fresh record always rejects. For a new release use its actual values, compare the tag commit and published digest independently, and supply fresh GitHub check-runs JSON for that commit. Omitting CHECK_RUNS leaves all contexts missing. The collector checks the sidecar, safe archive inventory, notices, privacy patterns, pinned assets and tracked source bytes. It never installs the archive. Untracked generated output still requires review. A matching source subset cannot establish how generated assets were built.

The version 1 schema follows the [generated record](evidence/releases/v0.1.0-alpha.4/acceptance.json). Keep build, expected, environment targets and CI fields intact. Complete the following fields.

1. In each environment record `os_version`, `machine`, `browser` and `runtime`. Put storage observations in machine or the linked test log. Record the actual sign-in path and any enabled login method.
2. For each check record `pass`, `fail` or `deferred`, a specific observed result, an HTTPS evidence link and `reviewer` as a role or neutral ID. Reviewer attribution is required for deferred checks too. The reviewer must open links and confirm they support this digest. The validator checks link form only. Changing attribution or evidence requires fresh approval.
3. Each manual deferral needs `risk`, `mitigation`, `owner` (role) and a future ISO date in `expires`. Link the deferral rationale. Failure, missing CI, expired build reviews, privacy and license review cannot be waived. Hardware exceptions keep the underlying physical tests open.
4. Keep `decision` at `reject` while blocked. For a proposed acceptance set it to `accept` or, with deferrals, `accept-with-limitations`. Run the report target. The review ID hashes every field except approval, including the artifact digest, source, results, policy and decision.
5. Obtain explicit approval referencing the review ID and every exception. Set `approval` to an object containing `role`, `date` (YYYY-MM-DD), `url` (HTTPS decision record), `review_id` and `exceptions` (sorted deferred check IDs, otherwise an empty array). Run verify again. Any changed evidence requires fresh approval. Preserve the reviewed JSON under `docs/evidence/releases/<tag>/acceptance.json`. For multiple assets use separate records and dispatch each separately using the workflow record filename input.

## Hosted enforcement

[Workflow](../.github/workflows/release-acceptance.yml) runs policy tests on PRs and release pushes. The distribution job is an explicit dispatch from the protected release branch for an existing candidate tag. Only `arelis-offlink` may dispatch or rerun distribution. The job verifies that `RELEASE_READ_TOKEN` belongs to that account before checkout. Use a fine-grained token scoped to this repository with read-only Contents and Metadata for checkout, release downloads and branch rules. Checkout does not persist credentials.

The distribution job grants its built-in `GITHUB_TOKEN` only `checks: read`. A separate step uses it to list check runs for the resolved tag commit. Neither token has publishing duties. The PR policy test job keeps its own read-only checkout and requires no release secret.

Restrict changes to the repository variable APPROVED_RELEASE_REVIEW_ID to authorized reviewers. After reviewing evidence, set it independently to the approved hash. Never place the token in an evidence file.

The job resolves the actual tag, downloads the exact asset and sidecar, checks live protection requirements and GitHub Actions results, reruns verification, and compares the independent approval. Missing settings, changed rules or truncated check responses block the job. Local JSON alone cannot authorize hosted distribution. Require a successful distribution run for these bytes before promotion. The job does not publish, revoke assets or change repository rules. Direct GitHub release creation remains possible outside this workflow.

Run `python3 -m unittest discover -s tests -p test_release_acceptance.py -v` to exercise approval, integrity and failure paths.

## Refresh the release status

Update `config/release-traceability.json` when nominating a candidate; retain older evidence. Complete observations and reviewer roles in the existing acceptance record. Do not copy results between archive digests.

```sh
python3 scripts/release_traceability.py --write
python3 scripts/release_traceability.py --check
```

`--check` rejects missing references, stale candidate pins, changed policy, conflicting decisions and a stale generated page. It performs no network or archive operations. HTTPS evidence still needs human review; use the exact-archive acceptance verifier before approval.

[Independent reader acceptance](testing.md#independent-reader-acceptance) remains open for #40 and #42. The generated status page records that limitation; automated navigation checks cannot close it.
