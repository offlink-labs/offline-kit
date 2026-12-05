# MAP-03 guided offline run

The single launcher is on the Mac, uses the Mac's `/usr/bin/python3`, and keeps its checkpoint on the Mac so it can remain open while the SSD is safely ejected. It invokes the existing SSD acceptance runner without changing its budgets, network settings, or package data outside the existing consented trial.

## One command

Run in Terminal on the M1:

```sh
/usr/bin/python3 -B "offline-kit/scripts/map03_guided_acceptance.py"
```

1. Let the read-only preflight finish. Save work, connect power, quit Chrome/heavy apps, and disconnect Wi-Fi, Ethernet, VPN and tethering. Type `OFFLINE` when prompted.
2. Answer the runner's network confirmation and temporary install/remove consent. It preserves the original Portugal import.
3. When prompted, open `http://127.0.0.1:8768` in Chrome. Sign in as `kit` with the current password printed in the runner terminal; it changes when the server restarts. Run interactively so the password can be displayed. Automated API/range requests receive that password through a private pipe, and the browser harness receives it through stdin; credentials are not written to evidence logs. For Catalog, open Library/Browse, clear category/search filters and open an existing local item; confirm its details/content load. For Chat, use an already installed local model, send “What should I open to view the offline worldwide overview?” and wait for a visible response. Answer `y` only if both actually work. An unavailable model/service, disabled Send or an untested check requires `n`. Do not download models, update search indexes or change settings to pass the check. The browser harness measures rendering, zoom and requests automatically.
4. If phase 1 passes, close other SSD services/files, keep this Terminal open, and safely eject OFFLINE-KIT in Finder. Press Return **before reconnecting** so the launcher can observe the absent mount.
5. Reconnect/unlock the same SSD and press Return. The launcher automatically resumes the saved report and the runner verifies the volume UUID. Repeat the offline and app prompts.
6. Return the printed evidence path and `evaluation.json`. Restore the previous network settings afterward.

If interrupted while awaiting remount, rerun the same command; it resumes the saved attempt. It stops on a failed/ambiguous first phase and does not select an arbitrary latest report. A completed incomplete attempt is not reported as a pass. Do not delete evidence or auto-answer prompts. For a deliberate fresh attempt, use a new local checkpoint path with `--state /absolute/local/path/new-attempt.json` after reviewing any cleanup requirement.

## Remaining manual evidence

The runner also asks whether Maps reported SSD/map unavailable cleanly during disconnection and recovered afterward. Its phase-1 server has already stopped, so this launcher does **not** prove live mount-loss behavior. Answer `n` if you did not independently observe that behavior. Successful remount is not a substitute; this specific technical gate stays open for a separately arranged live recovery check. Do not unplug a busy drive to manufacture that observation.

No matching legal decision is supplied by default. The runner retains technical results but overall acceptance remains incomplete without one. If an approved, matching decision exists, pass `--license-review /absolute/path/to/approved-decision.json`. This launcher neither grants nor fabricates approval.

MAP-03 retains its existing **1 GiB** browser RSS gate. MAP-02 retains its accepted full-detail style, 32-tile cache and **1.3 GiB** gate.

## Validation — 2026-11-22

Seven launcher fixture tests passed (failed/wrong-candidate rejection, mount absence, reconnect checkpoint, symlink rejection, interrupted-run report recovery truthful incomplete status and rejection of an SSD-hosted interpreter). Twelve tests passed with the existing runner helper suite. The real read-only prerequisite check passed on Apple M1, 8 GiB RAM, APFS SSD, Python 3.12.16, Chrome 158.0.8127.37, Node v22.23.5, staged Playwright and pinned global overview. The full offline trial and physical eject/remount have not been run by this launcher.

For a preflight-only check, append `--preflight` to the command above. Full workflow and numeric budgets: [MAP-03 evidence](../evidence/maps/map03/README.md).


## r7 checkout correction — 2026-11-22

The launcher now targets `/Volumes/OFFLINE-KIT/M1-maps-r7/checkout` for both backend and built frontend, using the corrected collector from the Mac. The sealed r7 scripts and app assets are unchanged. The default checkpoint is `map03-diagnostic/guided-r7-state.json`; old-checkout failures remain in `guided-state.json` and their original SSD evidence directories. Confirm the launcher prints the r7 checkout before typing OFFLINE.

The old-build attempt `20261122T233720Z-701a4ff9` ended after the operator declined install consent; the server stopped and its regional registry was empty. Fourteen launcher/runner tests passed after this correction.

## Keyboard check correction — 2026-11-22

The failed r7 run `20261122T235644Z-41865dbb` timed out during keyboard pan. The harness focused the nonfocusable outer `.map-canvas` div instead of the interactive `canvas.maplibregl-canvas`. An isolated headless browser DOM fixture reproduced the failure to deliver ArrowRight through wrapper focus and passed with inner-canvas focus. The collector now uses the corrected local browser harness while serving the unchanged r7 app. It checks actual focus and waits for a changed frame plus idle within the same five-second timeout. This validates the harness correction, not the actual map pan on a fresh M1 acceptance run. Fourteen Python helper tests and Node syntax validation passed. No acceptance run, physical eject, package mutation or checkpoint reset was performed.

## Chat recovery — 2026-11-22

The failed run `20261123T001129Z-1df47239` is preserved. Its file hashes and failed checkpoint copy are under `map03-diagnostic/chat-recovery/` on the Mac. The original checkpoint is unchanged; use `--state map03-diagnostic/guided-r7-chat-restored-state.json` for the next attempt.

Ollama's desktop process used an empty Mac model store. Existing `gemma3:1b` files on `/Volumes/OFFLINE-KIT/offline-kit/models/ollama` passed all six manifest-referenced SHA-256 checks. No download was needed. The real r7 Chat endpoint produced an answer and viewer-guide citation using this model with networking connected; this is not offline acceptance. The previous “ready” prompt failed the grounded catalog lookup, so the manual question is now “What should I open to view the offline worldwide overview?”. Answer quality is separate from this availability smoke check.

In Terminal A, keep this foreground service running during Chat checks:

```sh
OLLAMA_MODELS="/Volumes/OFFLINE-KIT/offline-kit/models/ollama" OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 OLLAMA_NOPRUNE=1 /Applications/Ollama.app/Contents/Resources/ollama serve
```

Disconnect external networks. In Terminal B, run `/usr/bin/python3 -B "map03-diagnostic/verify_chat_offline.py"`. It checks network isolation before and after the real Chat request, saves evidence on the Mac, stops its temporary app server, and unloads Gemma before the Maps workload. It does not start acceptance. Only continue if it prints `passed: true`.

Run the guide with the new state path above. At the Catalog/Chat prompt, use the browser and verify both checks yourself. Before a requested safe eject, stop Terminal A with Ctrl+C; after reconnecting the SSD, restart that same command before continuing the guide. Never force eject a busy drive. This does not satisfy the separate live mount-loss observation gate.

Validation: 14 launcher/collector tests pass; helper syntax passes; connected-network refusal confirmed; read-only M1 preflight passes. Offline Chat verification remains for the disconnected operator run. Both memory gates are unchanged.

## Confirmed Chat refusal cause

The operator supplied the exact failed prompt: `this is a test`. Repeating it against the r7 Chat endpoint returned HTTP 503 with `No matching catalog content found`. The grounded adapter intentionally requires indexed content; no app or model change is needed to bypass that guard. The narrower viewer-guide question succeeds through the real Gemma inference path. The offline Chat precheck now saves HTTP error bodies and keeps its server alive until the operator finishes both browser checks. A nonempty API answer alone no longer marks that precheck passed. Failed acceptance evidence and memory gates are unchanged.
