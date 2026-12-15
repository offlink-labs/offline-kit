# Troubleshooting

For installation and first-run failures, start with [common onboarding issues](onboarding/TROUBLESHOOTING.md).

First verify the SSD is mounted and you are using the **actual checkout directory**. The canonical `/Volumes/OFFLINE-KIT/offline-kit` is only an example; the project can live at the volume root.

| Symptom | Check | Recommended action |
| --- | --- | --- |
| `No such file or directory` | SSD mount / checkout path | Find `bootstrap.sh`; don't reformat the disk |
| Browser reports that the session ended | Local UI session has ended | Restart the launcher and open its printed home URL on the same Mac |
| Chat reports no matching catalog content | No eligible retrieved passage | Search for matching text, index permitted sources if needed, then ask a supported question; `make chat` is the separate ordinary CLI chat path |
| UI bundle missing | `frontend/dist/index.html` absent | Stage verified frontend bundle or build on a provisioned development Mac |
| Python runtime missing | `projects/offline-lab/.venv/bin/python` absent | Read [offline rebuild](OFFLINE_REBUILD.md); clone alone is insufficient |
| Chat unavailable, search works | Managed Ollama or model missing | See [Ollama setup](OLLAMA_OFFLINE_SETUP.md) and [models](ai/models.md) |
| Ollama port already occupied | Unrelated process on `127.0.0.1:11435` | Inspect the listener; do not kill arbitrary processes. Host Ollama on 11434 can stay running |
| Search returns nothing | No content, stale catalog or format excluded | `make index-stats`, then `make index`; inspect [coverage](knowledge/search.md) |
| File listed but no text | Metadata-only binary, PDF lacking extractable text, extraction cap | Review [search limits](knowledge/search.md) |
| Semantic search unavailable | Disabled by default / embedding model missing | Review [opt-in model steps](ai/models.md) |
| Swapping / heavy memory use | Small M1 tests already showed warning pressure | Reduce concurrent activity; measure, don't silently change defaults |
| Source citation seems wrong | Retrieval/edition/freshness problem | Check [RAG limitations](ai/rag.md) and expected source passage |

## Non-destructive diagnostics

From an already provisioned development checkout:

~~~bash
bash bootstrap.sh developer-tools
bash bootstrap.sh plan
bash bootstrap.sh doctor
make index-stats
make semantic-status
~~~

On a Mac without Command Line Tools, `make` may trigger an installer prompt. Follow [Command Line Tools guidance](COMMAND_LINE_TOOLS.md) rather than expecting any `make` command to install them silently.

Launch the UI with `bash scripts/serve_ui_offline.sh` and browse `http://127.0.0.1:8011/`. The default launcher opens the app directly on the same Mac. If the port is busy, identify the owning service; do not forcefully kill unknown processes.

## Make a good bug report

In Settings → **Diagnostics & support**, select **Create support report**.
Review the full preview, optionally exclude recent events, then select
**Export report** to save `offline-kit-support-report.json`. Nothing is uploaded.
Send the saved file yourself only when you choose. The preview expires after ten
minutes; creating another report captures fresh state. Missing diagnostics do not
prevent exporting the available health information. If diagnostics are corrupt,
**Clear diagnostics** can reset only that store after confirmation.

This first report covers backend startup/shutdown and browser indexing outcomes.
It does not include raw service logs or a build identifier; include the release
version separately if known. If the application cannot start, use the existing
non-destructive CLI checks above. Native startup-failure export is not included.

Use a disposable, synthetic sample. Record OS/hardware/RAM, checked-out commit, exact model tag, command, disconnected/online state, expected behavior, observed result and redacted error. Do **not** upload private prompts, paths, tokens, real PDFs or conversation databases.

For restoration and unmount issues, use [recovery](RECOVERY.md) and [safe removal](getting-started.md#safe-shutdown-and-removal).
