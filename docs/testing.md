# Run specialist checks

Use disposable workspaces and synthetic fixtures. Keep the command, revision, device, connection state and evidence path with each result. A successful recorder run still needs review against its acceptance criteria.

## Measure M1 response time and memory

Run after functional acceptance on the intended M1 with 8 GB. Use the account
whose offline Python and Ollama runtime works; the helper installs and downloads
nothing. Connect and unlock the drive, disconnect Wi-Fi, Ethernet, VPN and tethering,
and close unnecessary apps/Safari tabs. Keep other app activity unchanged during capture.

Stop the kit UI with Ctrl-C and its managed Ollama with `bash bootstrap.sh stop`
from that workspace. The helper refuses occupied ports and never stops an existing
service. Its isolated Ollama uses 11435 and its UI uses 18019. The normal kit
Ollama also uses 11435, so stop that owned service first. Leave unrelated listeners running and postpone
the capture if either test port is occupied.

```sh
bash scripts/measure_m1.sh --confirm-offline
```

Run from the trusted checkout. Safari opens automatically. If prompted, use the
`kit` username and temporary password printed in Terminal. Keep that password out
of reports and shared logs. Keep the measurement
tab visible without interacting; the browser phase has a ten-minute timeout.
The helper copies verified code/UI/config/model assets into a disposable workspace,
performs one synthetic Search and four Chat requests, and records memory and swap.
It stops only services it started and leaves other Safari tabs alone.

Keep both printed `report.json` paths: the SSD copy is under `runtime/m7-measure-*`
and the fallback under `/private/tmp/offline-kit-m1-results-*`. Use the exact printed
path; Finder's Command-Shift-G opens its folder. Copy temporary reports before a
restart and close the measurement tab afterward. Share the report, not the whole
workspace. Model copies and logs remain for diagnosis, roughly 1 GB per run; there
is no automatic recursive cleanup.

`captured` means observations were collected, not that performance passed.
`incomplete` retains partial measurements and the failure stage/type. Keep that
report too. Ctrl-C or SIGTERM stops owned services and attempts a partial report.
This measurement does not require another physical eject/rebuild/recovery run.

The [measurement contract and evidence](M7_MEASUREMENTS.reference.md) defines
counter scope, sampling, isolation and earlier results. Do not add group footprints
as total unified memory or treat existing swap alone as failure. Disconnection is
operator-attested. A developer may use `python3 scripts/measure_m1.py --development`
with a prepared runtime; it bypasses the target restriction and never qualifies an
M1 or asserts physical disconnection.

## Record an M1 trial day

Use the provisioned Python 3.11 or newer from the account whose offline rebuild
passed. Substitute its verified interpreter if `python3` selects an older system
version; do not install another interpreter for this check. Review the
[question targets](M8_QUESTION_REVIEW.md), unlock the drive, start the normal kit
with its existing model/settings, and disconnect every network path.

```sh
python3 scripts/m8_trial_session.py --confirm-offline
```

Confirm the prompted M1/offline conditions. During the ten-minute active period,
use Search, previews, cited Chat and saved history with the selected library.
During the announced two-minute recovery period, stop sending requests and leave
services/settings unchanged. After sampling, enter task counts, feature outcomes,
content scale, Safari Network request durations and operational results. Safari
request timings must be read from its Network panel; the recorder does not measure
rendering time. Use `not_exercised` for operations you did not perform.

Keep prompts, answers, source titles and personal paths out of notes. Record
shutdown/eject results before disconnecting; finish the recorder before unplugging.
Keep the exact new `runtime/m8-trial-*/report.json` path printed by the recorder;
do not select a report by a wildcard guess. It does not start/stop services, change
settings, send prompts, collect history or make network requests.

Retain reports from seven distinct local calendar dates. Repeated sessions on one
date, shortened smoke runs and `--development` sessions do not substitute for M1
trial days. Review missing/error-bearing counters; a report is not an automatic
pass. Run normally: an additional macOS sandbox can block process inspection.
The [trial sampling contract](M8_TRIAL.reference.md) explains shared-process scope,
missing counters and the earlier acceptance status.

## Repeat source-grounded evaluation

Prepare the reviewed evaluation workspace and leave the configured local model service running. Substitute its path.

```sh
projects/offline-lab/.venv/bin/python -B scripts/evaluate_m8.py --workspace /path/to/reviewed-evaluation --infer
```

Use the existing verified Python path if it differs; do not install a runtime for this check. Without `--infer`, the runner checks retrieval only. Reports go to new private directories within the isolated evaluation workspace. The shared local model and production conversation data/settings are unchanged. It retains raw answers privately and marks answer review pending. Check source identity, expected passage, citation and refusal behavior independently. Refresh dependency review from the current configuration records before a build. Preserve accepted rollback artifacts until a newer archive passes its gates.

## Maintain the trial and review recovery

After meaningful configuration/project changes and weekly during the trial, create
and verify a new [encrypted metadata snapshot](RECOVERY.md#create-and-verify-a-backup).
Retain previous snapshots. Before a release, restore one into a new disposable
directory and compare hashes/modes. Conversations, downloaded models/content and
the evaluation workspace are outside that backup; preserve them separately when
needed. Keep private manifests and raw answers out of shared evidence.

When source bytes change, check provenance and rights, reindex/verify and rerun the
affected questions. Advance upstream verification dates only after actual checks.
Review the current npm applicability records before building and whenever bound
inputs change; an expired date needs a new assessment, not a date edit. After OS,
account, device or runtime changes, repeat the relevant provisioning, recovery and
performance checks. Retain the accepted rollback artifacts until newer bytes pass
their own gates. The old December 13 deadline remains in the dated trial record.

## Check music metadata and delivery

Generate original fixture tones with the development FFmpeg installation. The kit-runtime check disables those optional tools during scanning and delivery.

```sh
python3 -m unittest discover -s tests -p test_music_catalog.py -v
projects/offline-lab/.venv/bin/python tests/check_music_kit_runtime.py
python3 tests/measure_music_catalog.py
```

Record whether the interpreter is the installed kit runtime or a development environment. Keep browser decoding and target-hardware playback separate. The [catalog reference](music/CATALOG.reference.md) preserves format readers, artwork limits, identity rules and response contracts.

## Replay a map candidate

Inspect supported arguments before supplying a local archive.

```sh
python3 scripts/validate_map14.py --help
python3 scripts/benchmark_map14.py --help
```

Use a fresh scratch directory and keep archives and reports outside the release tree. Archive validation alone cannot establish usable detail. Open the installed map in a new browser context with external connections denied. Check regional range reads and familiar streets beyond the world overview. Review [catalog operations](maps/operations.md) before refresh or rollback.

### Regional discovery and lifecycle replay

To inspect production metadata, open **Download → Browse regional maps** and search
for Malta; stop before confirming a transfer. For an offline fixture run, use
`frontend/tests/check-map13-browser.py` in a temporary checkout with the reviewed
frontend dependencies. It intercepts requests, presents 50 synthetic options and
simulates the UI lifecycle; the fixture catalog is never bundled. The Python
lifecycle tests use synthetic providers and temporary workspaces:

```sh
python3 -m unittest discover -s tests -p test_map13.py -v
```

Keep fixture results separate from real provider downloads and target-device
acceptance. The [regional contract](maps/MAP_13.reference.md) preserves package,
space and receipt rules. [Map catalog operations](maps/operations.md#discover-local-candidates)
covers local provider-snapshot discovery.

## Shared checks

[Contributor instructions](contributing.md) cover baseline tests and both handbook editions. [Release acceptance](RELEASE_ACCEPTANCE.md) defines artifact and physical-device gates. Preserve historical evidence even when newer checks pass.

## Check directory updates

Use web-test dependencies, a temporary workspace and synthetic directory exports.

```sh
python3 -m unittest discover -s tests -p test_knowledge_index.py -v
```

For browser acceptance, deny non-loopback requests, search for Kiwix, change
filters, preview the current ZIP and apply a newer test export. Reload and check
persistence, then find Kiwix through main Search. Keep the test export separate
from the production directory. Preserve the [directory API contract](knowledge/knowledge-index.reference.md).

## Independent reader acceptance

Independent reader acceptance for #40 and #42 remains open. Ask two readers who
have not worked on this consolidation to use the website handbook and the
relocated offline handbook. Use the same source revision for both editions and
record the archive digest for packaged runs. Automated checks do not replace
these observations.

Give each reader the handbook entry point. Do not give hints, navigation paths or
this answer key. Start a separate timer for each task:

1. Find the supported setup instructions. Identify the supported platform and
   when setup needs internet.
2. Find the backup and recovery instructions. Identify how to preserve the
   original drive and choose a separate restore target.
3. Find the current release approval decision. State the candidate version and
   whether distribution is approved.

Pass requires every task to take less than 120 seconds without help, in both
editions, for both readers: twelve observations. Each reader must identify the
correct candidate from the release-status page. A failed task stays open until
navigation is corrected and a fresh independent reader repeats it. Record whether
prior exposure to the other edition affected the result; alternate edition order
between the two readers.

Before the sessions, the coordinator checks the answer key against the nominated
record: Installation, Back up and restore, and Current release decision. Do not
assume a historical candidate has the same decision as a newly built archive.

Record one row per reader, edition and task. Use reviewer roles or neutral IDs,
never personal identifiers.

| Reader | Edition | Task | Source revision | Archive SHA-256, if packaged | Seconds | Help given | Candidate identified | Result | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending | Pending |

Keep the observation record with the candidate evidence. Include the procedure
revision and a durable evidence link. Leave #40/#42 open until the required
observations have been reviewed. Source navigation tests and browser checks may
pass while this gate remains open.

## Review captured network observations

Issue #38 remains open until real process and browser captures have been reviewed.
`check_network_observations.py` checks supplied observations for contradictions.
It does not collect traffic, prove a capture complete, establish disconnection or
approve a release. Synthetic tests exercise the checker only.

### Collect the evidence

Use disposable fixtures and the exact candidate. Record its source revision and,
for a packaged run, archive SHA-256. Keep raw captures private: HAR files can
contain queries, document text, cookies, tokens and request bodies. Publish only
reviewed evidence with private data removed; keep the originals under controlled
access for review.

Run provisioned startup, search, reading, chat, maps, diagnostics and restart once
connected and once disconnected. Do not install a capture tool, grant privileges,
change host networking or interrupt valuable storage without the relevant
operator authorization. Record how the operator verified network state and
restore it afterward. A manifest's `connectivity` field records intended state;
it is not proof.

Use a process-aware collector that records attempted connections and datagram
sends, including failed attempts. A packet-only capture cannot see every blocked
attempt or attribute it reliably to a process. Retain the original collector
output and its command/version, permissions, capture interval, dropped-event
counts and conversion procedure. A normalized JSONL export is an input to this
checker, not a replacement for original evidence.

Include the backend, browser, model process and every child process. Record stable
process identities that distinguish PID reuse, their parent identities and
executable provenance. Capture the browser's HAR alongside process observations.
An unrelated browser session must not stand in for the kit session. Run a separate
host control with the kit stopped and otherwise comparable conditions. Never
subtract an application attempt merely because the host control contacted the
same address.

For explicit online operations, select the existing operation ID from
`config/data-ownership.json`. Review actual destinations, redirects and payloads
against its contract and the explicit action that triggered the operation.
The checker repeats the inventory contract in its report; it does not approve
arbitrary destinations because an operation ID was supplied.

### Prepare one journey bundle

Keep each journey's manifest and four capture files together. File descriptors
contain a relative `path` and the SHA-256 of its exact bytes. The checker rejects
missing files, symlink escapes, changed hashes and empty required observations.
A legitimate empty host control needs separate review; this conservative checker
will not turn it into a validated control.

The manifest uses these fields:

```json
{
  "schema": 1,
  "journey": "search",
  "source_revision": "FULL_40_CHARACTER_LOWERCASE_COMMIT",
  "archive_sha256": null,
  "connectivity": "disconnected",
  "collector": "Collector name, version, command and normalization procedure",
  "application_window": [100, 110],
  "control_window": [10, 20],
  "root_processes": ["backend-start-identity", "browser-start-identity", "model-start-identity"],
  "captures": {
    "processes": {"path": "processes.json", "sha256": "EXACT_FILE_HASH"},
    "application": {"path": "application.jsonl", "sha256": "EXACT_FILE_HASH"},
    "host_control": {"path": "control.jsonl", "sha256": "EXACT_FILE_HASH"},
    "browser": {"path": "browser.har", "sha256": "EXACT_FILE_HASH"}
  }
}
```

Replace the illustrative values with captured values. Windows and event times
are Unix seconds; the host-control window must be separate. Omit `operation`
for ordinary offline use, even during the connected run. For an explicit online
operation, add its inventory ID, such as `"operation": "pack-download"`.
Disconnected runs still reject external attempts with that field present.

`processes.json` is an array of objects with `id`, positive integer `pid`,
`parent` (another identity or `null`) and `executable`. Preserve the complete
ancestry needed to attribute descendants. Roots identify independent backend,
browser and model trees; a reviewer must verify that none are missing.

Each line in the application and host-control JSONL files has this shape:

```json
{"timestamp": 105, "process_id": "backend-start-identity", "address": "127.0.0.1", "port": 8000, "action": "connect", "transport": "tcp"}
```

`action` is `connect` or `sendto`; `transport` is `tcp` or `udp`. Record destination
IP addresses, including IPv6. Keep failed attempts. Application process identities
must resolve in the tree. Host-control observations are counted separately and
never used to excuse application traffic. HAR entries need `startedDateTime` and
`request.url`; preserve the original HAR for payload review.

### Run the checker

From the source checkout, use an unused output path:

```sh
python3 scripts/check_network_observations.py /private/tmp/capture/manifest.json \
  --output /private/tmp/capture/review-needed.json
```

Exit code **1** means missing/invalid evidence or an observed contradiction.
Exit code **2** means the supplied observations are internally consistent but
capture review remains required. The command never returns a release-acceptance
success. It does not overwrite an earlier report.

The report binds the supplied captures by their byte hashes. It also records
canonical JSON content hashes for the manifest and existing inventory, so the
scope and operation contract can be compared during review. It omits URL paths,
queries, headers and bodies; destination hosts/IPs can still be sensitive.

For each of the fourteen ordinary journey runs, an independent reviewer must
check original collector output, process coverage, event loss, browser linkage,
host control and network state. Require zero unexplained external attempts and
zero external requests during offline tasks. Review online downloads separately
against inventory destinations and payloads. Record procedure revision, candidate,
result, reviewer role and durable evidence in the existing acceptance evidence.
Repeat the applicable checks in #17. A report marked `capture-review-required`
cannot close #38 or supply a passing physical or privacy acceptance result.

## Trace updater and workspace recovery writes

With the hash-locked CI and optional updater dependencies installed, run:

```sh
python3 scripts/trace_update_recovery.py --output-dir /tmp/update-recovery-traces
```

Use a new output directory. The tracer creates disposable signing authority and
synthetic workspace data; it does not accept an existing user workspace. It checks
TUF apply, rollback, interruption, resume and abandonment, then explicit workspace
backup/restore and rejection paths. Unexpected network attempts and undeclared
fixture paths fail the run. Observed stores and operations must belong to the
corresponding journey in the ownership inventory.

The updater CI jobs run this check on Linux and Apple Silicon macOS. Python audit
events and persistent file hashes do not establish complete native syscall or
packet capture. These fixtures do not qualify physical media, every supported
data class, production enrollment or independent acceptance. Keep those gates
open and bind any release observations to the exact archive digest.
