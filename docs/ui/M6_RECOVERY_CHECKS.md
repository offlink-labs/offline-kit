# M1 disposable recovery checks — passed

The user has already passed native accessibility, browser privacy, real Ollama
refusal/stop/restart/reuse, canceled/failed fixture jobs, and missing Kiwix app
checks. The user subsequently confirmed all three scenarios below passed on the
M1, including restoration. See the [final acceptance record](../TARGET_M1_ACCEPTANCE.md#final-m6-disposable-recovery-results--2026-11-13).
This procedure is retained for repeatable regression checks; it is no longer an
outstanding M6 validation task.

## Start on the M1

Keep the real SSD connected. Networking can remain disconnected. Stop any prior
recovery fixture before starting another one. In Terminal run:

```bash
PYTHONDONTWRITEBYTECODE=1 \
/Volumes/OFFLINE-KIT/offline-kit/projects/offline-lab/.venv/bin/python \
/Volumes/OFFLINE-KIT/offline-kit/tests/ui/recovery_fixture.py
```

Open **http://127.0.0.1:8022/** in Safari. This is distinct from the real app
(8011) and previous all-tab fixture (8020). The Terminal prints `READY` and a
command list. Type fixture commands into that same Terminal and press Return;
they are handled by the fixture, not by your shell. Do not paste them into a
different Terminal window.

This fixture creates a fresh local temporary kit with one **Recovery guide**
document and model `fixture:1b`. It cannot download, run real inference, launch
apps, or change your real catalog/models. No root-path argument is accepted.
The production browser bundle and API are used, with a simulated model and
disabled real jobs/app handoffs. Each command automatically restores the previous
scenario before applying the next one. `status` reports the current scenario.

Before testing, check Library shows Recovery guide, preview it, and send
`recovery cabinet` in Chat. Expect a synthetic answer about seven blue notebooks
and a local citation. These fixture answers do not measure model quality.

## 1. Missing model

1. In the fixture Terminal type `missing-model` and press Return.
2. Reload Safari with Command+R. Open Settings: expect **Selected model
   unavailable**. Open Chat: expect **Local model needed**, with Send disabled.
3. Confirm Search/Library still work. The simulated service is reachable but its
   installed-model list is empty; this differs from stopping Ollama.
4. In Terminal type `restore`, reload Safari, and confirm Chat answers
   `recovery cabinet` again with a citation.

Record missing-model status, disabled Chat, working browsing, and recovery.

## 2. Missing catalog

1. Type `missing-catalog` in the fixture Terminal, then reload Safari.
2. Home should report **Catalog unavailable**. Settings should show the catalog
   as **Not indexed**. Library/Search should show an unavailable/error message
   rather than silently reporting a healthy empty library.
3. Do not reindex or modify files. The fixture has moved only its temporary
   SQLite catalog aside and preserves its original bytes.
4. Type `restore`, reload Safari, and confirm Recovery guide reappears, its
   preview still contains seven blue notebooks, and Chat works again.

Record missing-catalog diagnostics, browsing failure, and restored preview/chat.

## 3. Missing SSD root (simulated)

1. With no request in progress, type `missing-ssd`, then reload Safari.
2. Home should show **Drive unavailable**. Settings should show a failure with
   **Retry settings**. Chat must not allow sending; browsing should fail clearly.
3. The fixture renames only its own temporary root. **Do not unplug or unmount
   the real SSD.** The app's static files remain accessible so you can inspect
   the error UI. API checks also verify that reads/writes fail and do not recreate
   the missing root.
4. Type `restore`, reload Safari, and confirm Settings, Library, source preview,
   saved fixture conversations and Chat work again.

This restores the same directory identity. A physically replaced/remounted disk
can require restarting the real service; this fixture does not validate USB
hardware, physical unmount, or the M7 backup/rebuild/recovery gate.

## Finish and report

Type `quit` (or press Ctrl+C) in the fixture Terminal. Wait for **Fixture stopped;
temporary data removed.** Then stop any real UI/model services before ejecting
the SSD. Exiting also cleans up a hidden temporary root/catalog if a scenario
was still active.

```text
macOS version / Safari version:
Missing model: warning / Chat blocked / browsing works / restored:
Missing catalog: diagnostics / browsing fails clearly / preview and Chat restored:
Missing SSD root: unavailable / actions blocked / history and source restored:
Fixture quit and cleanup:
Any errors:
```

If startup reports a port conflict, leave the existing process alone. Use
`--port 8023` at the end of the launch command and open the printed address.

## Developer verification

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_ui_recovery_fixture -v
PYTHONDONTWRITEBYTECODE=1 python3 tests/ui/check_recovery_browser.py
```

The browser check starts/stops its own fixture on port 8022; do not run it while
the manual fixture is using that port. It blocks any external page request and
reports browser version and observed failure/recovery states. It requires the
already-installed Playwright browser; the manual M1 procedure does not.
