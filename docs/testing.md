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
