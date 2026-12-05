# Offline Ollama setup on the target Mac

Home, Search, Library, Download review and Settings work without Ollama. Chat
requires the Ollama app on the Mac and model files on the SSD.

## One-command setup and launch

On the M1 with the updated SSD connected, open Terminal and run:

```sh
bash /Volumes/OFFLINE-KIT/offline-kit/scripts/serve_ui_offline.sh
```

If Ollama is missing, the launcher offers to install the registered staged ZIP
into `~/Applications/Ollama.app`. Answer `y` once. It verifies the ZIP against
the recorded publisher SHA-256, validates archive paths and extraction bounds,
extracts into a private temporary directory on the Mac, and checks the app's
identity, version, Apple code signature and macOS application assessment before
publishing it. No manual unzipping, dragging, administrator password, Homebrew,
Node/npm or Command Line Tools is needed. The existing SSD Python environment
is used for setup; it must already be working on the target Mac.

The app is installed only when missing. Existing applications are preserved;
there is no automatic upgrade or overwrite. A declined prompt, missing/corrupt
ZIP, insufficient space or failed macOS assessment leaves Chat unavailable,
with a specific error, while the browser UI continues. Noninteractive execution
cannot approve installation: rerun in Terminal. Quarantine and macOS security
checks are never disabled. The helper makes no download requests or model pulls;
macOS still controls its own application trust assessment.

After installation, bootstrap starts the command directly with the SSD model
store and binds it to `127.0.0.1:11434`; it does not open the Ollama desktop app.
An unrelated server on that port is rejected without stopping it. If an Ollama
menu-bar app is already running its own server, quit that instance and retry.
The next normal launch reuses the installed application without an install prompt.

Open `http://127.0.0.1:8011/`. Settings and Chat should show the local model ready.
To repair model startup while the UI is already running, the same setup is also
available through:

```sh
bash /Volumes/OFFLINE-KIT/offline-kit/bootstrap.sh start
```

Then choose **Refresh local status** in Settings or Chat. Startup problems are
reported in Terminal; runtime diagnostics are in `logs/ollama.log` on the SSD.
Ctrl-C stops the UI. To stop the toolkit-owned model server and safely eject:

```sh
cd ~
bash /Volumes/OFFLINE-KIT/offline-kit/scripts/eject_offline.sh
```

Helper cleanup is automatic. This uses macOS system utilities and does not need
`make` or Command Line Tools. Wait for “Safe to unplug.”

## Staged artifact and validation

The registered installer is `installers/staged/Ollama-darwin-v0.40.16.zip`.
Its recorded publisher SHA-256 is
`4715531bc49d21337381b193765041e535a9fb4716f84e5d6eccc3a9af1b5303`.
The app requires macOS 14 or newer; this setup path targets Apple Silicon.

For a diagnostic validation without installing anything:

```sh
/Volumes/OFFLINE-KIT/offline-kit/projects/offline-lab/.venv/bin/python \
  /Volumes/OFFLINE-KIT/offline-kit/scripts/install_ollama_offline.py --verify-only
```

On 2026-11-13, the staged archive passed its checksum, extraction, app identity,
code-signature and macOS assessment checks on an Apple M5 running macOS 26.4.1.
A real temporary installation of that app started successfully against the
existing SSD models. The production `/api/runtime` reported `gemma3:1b` ready;
`/api/chat` answered a synthetic local-source question correctly with a citation
in 1.93 seconds. Unsupported content was refused, responses were `no-store`,
repeat startup reused the PID, and shutdown succeeded. The temporary app,
catalog and chat state were removed; the existing installed application was
preserved. No model download occurred. This was an in-process API check with
real local inference, not a browser or physically disconnected M1 pass.

The 164-test suite passed, including fake-drive coverage for confirmation
refusal, noninteractive refusal, install/repeat behavior, corrupt and unreviewed
archives, unsafe ZIP paths/links, signature failure cleanup, destination
protection, and bootstrap discovery/server configuration.

On 2026-11-13, the user confirmed that Ollama installed automatically on the M1,
Settings showed the runtime available, and Chat worked offline with citations.
This closes the target-M1 installation/readiness/cited-Chat blocker. See the
[user-reported result record](TARGET_M1_ACCEPTANCE.md#post-redesign-m1-validation-passed--2026-11-13).
The subsequent M1 report passed refusal, Chat after refusal, service stop/start,
repeat startup, accessibility/privacy, canceled/failed fixture jobs and missing-app
checks. Missing model/catalog/SSD-root fixture checks and restoration subsequently
passed on the M1; see [recorded recovery checks](ui/M6_RECOVERY_CHECKS.md).

## M1 validation procedure (installation and offline cited Chat passed)

1. Disconnect networking and run the one-command launcher above. If no app is
   installed, approve the staged installation and retain its Terminal result.
   If the app is already installed, do not remove it just to force this test;
   record that existing-app startup was exercised.
2. Open Settings and confirm the local model is ready, then open Chat and send
   a question supported by a known indexed text document. Use source keywords:
   the current retriever requires every query word to match, so extra question
   words can produce a no-matching-content message even when Ollama is working.
3. Verify the answer against the cited source. Ask an unrelated question and
   confirm an explicit no-matching-content response.
4. Stop the UI and toolkit model service; relaunch. Confirm there is no repeated
   install prompt and Chat is ready again.
5. Report macOS/browser versions, whether installation was offered, and pass/fail
   results without private prompts or files. Complete the separate accessibility,
   privacy and disposable failure-state checks in `docs/ui/M6_ACCEPTANCE.md`.

M6 installation, offline use, accessibility/privacy and recovery validation have
passed. Final local code review also passed; this delivery closes M6 on merge; see [M6 acceptance](ui/M6_ACCEPTANCE.md).

Shutdown waits up to 15 seconds for tracked Ollama to exit. If it is still
running, stop fails and retains its PID record; wait and retry before ejecting.
No force-kill is used.
