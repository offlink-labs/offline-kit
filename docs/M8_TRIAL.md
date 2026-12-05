# M8 target-M1 trial and maintenance

**Not yet accepted.** The bounded v34 answer-quality gate passed, but broad retrieval
remains unresolved. The three existing private recorder reports are development
sessions on an Apple M5 dated 2026-11-14; none counts toward the target-M1 trial.
The current host is also an M5. Seven real disconnected days on the target M1
cannot be replaced by repeated synthetic runs or M5 measurements. Review the
[question targets](M8_QUESTION_REVIEW.md) before beginning.

## One daily recording

On the M1, connect/unlock the SSD, disconnect networking, start the normal UI
using the existing launcher, and use the existing model/settings. From Terminal:

```bash
python3 /Volumes/OFFLINE-KIT/offline-kit/scripts/m8_trial_session.py --confirm-offline
```

Use Python 3.11 or newer. If `python3` selects an older system interpreter,
replace it with the existing Python path from the account whose offline rebuild
passed (for example `projects/offline-lab/.venv/bin/python` under the checkout).
Do not install another interpreter for this check.

The guided recorder uses only Python's standard library. Before it starts, it
asks you to confirm the M1/offline session conditions. For ten minutes,
exercise Search, previews, cited Chat and reopening saved history with the
selected real library. The recorder then announces a two-minute recovery
interval: stop sending requests and leave services/settings unchanged. After
sampling, it asks for task counts, feature outcomes, Safari Network request
timings, shutdown/restart/eject/reconnect outcomes, and brief technical notes.
Do not enter prompts, answers, source titles, or personal paths. The combined
private JSON report is saved in a new `runtime/m8-trial-*` directory. It does
not start/stop services, alter settings, send prompts, collect history or make
network requests. Use the exact reported file path; do not select an older
report by a wildcard guess.

The report records Safari request durations only when you enter them from the
browser's Network panel; it does not automate Safari or measure rendering time.
Physical network disconnection remains your attestation. If an operation such
as restart/eject was not part of that day's session, choose `not_exercised`.

The guided report contains the task counts, content scale, feature outcomes,
request timings, operation results, and issue notes. Record shutdown/eject
results before disconnecting the SSD; do not unplug while the recorder is active.

Run on seven distinct local calendar dates and retain all reports. Multiple
sessions on one date do not count as multiple days. `--development` records a
separate development run; it never counts toward M1 acceptance. Short custom
durations are useful for smoke tests but do not substitute for representative
daily use. A report records counters, not an automatic pass/fail decision.

Sampling is every five seconds. RSS and physical-footprint peaks are sampled,
not absolute peaks; Safari/shared WebKit may include other applications. The
Ollama group includes all visible Ollama processes. Missing counters remain
explicit; process-inspection failures preserve system counters and mark the
report incomplete/error-bearing. Run this sampler normally: an additional
macOS sandbox can block `/bin/ps` even when system counters work. It sends no
network requests. The sampler does not attribute UI Python memory; retain the existing
[M1 measurement helper](M7_MEASUREMENTS.md) for a separate synthetic full-process
comparison. Do not add group footprints together as total unified memory.
Physical network disconnection is an operator attestation, not independently
measured by this command.

## Repeat the real-source evaluation

On the account with an existing working toolkit Python environment and the
normal configured local model service running:

```bash
cd /Volumes/OFFLINE-KIT/offline-kit
projects/offline-lab/.venv/bin/python -B scripts/evaluate_m8.py \
  --workspace /Volumes/OFFLINE-KIT/offline-kit/runtime/m8-evaluation-ncfs4ist --infer
```

Use the account's verified Python path if it differs; do not install anything
to run this command. Omitting `--infer` runs retrieval checks only. Reports go
to new private directories inside the evaluation workspace. This uses the
actual shared local model but isolates the evaluation catalog and retains raw
answers locally. It changes no model settings or production conversation data.
The evaluation runner always labels answer review pending; it cannot certify
its own generated answers.

## Maintenance checklist

- After meaningful configuration/project changes, and weekly during the trial,
  create a new snapshot in the selected encrypted backup destination and verify
  it. Retain previous snapshots; no automated pruning. See [recovery](RECOVERY.md).
- Before release, restore a snapshot into a new disposable directory and compare
  hashes/modes. UI conversations, downloaded content/models and this evaluation
  workspace are outside the existing backup scope; preserve them separately if
  required. Do not publish private backup manifests or raw responses.
- When source bytes change, check provenance/license, reindex/verify, and rerun
  affected questions. Advance upstream dates only after actual source checks.
- Reassess both npm applicability reviews before **2026-12-13**, and whenever
  bound inputs change. Do not extend their dates without a fresh assessment.
- After OS/account/device/runtime changes, recheck the relevant provisioning,
  recovery and performance flows. Preserve v1.3.0 as the accepted rollback
  baseline until a newer release passes its gates.
