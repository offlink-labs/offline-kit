# Troubleshooting

Start in the folder containing `bootstrap.sh`. Keep the original drive and files intact while you check the problem.

## Check the drive

If Terminal says **No such file or directory** or reports `SETUP-010`, reconnect and unlock the original drive. Check its name in Finder. macOS can change the mount path. Open the kit folder at its new location and [check the runtime](OFFLINE_REBUILD.md#alternate-paths-and-accounts).

| What you see | What to check |
| --- | --- |
| Unsupported format or SETUP-002 | Use [writable external APFS storage](../GETTING_STARTED.md#1-prepare-the-ssd). Keep a verified backup before changing formats. |
| SETUP-011 | Check that the kit is on an external volume and you can write to it. |
| SETUP-012 or unavailable sign-in storage | Check ownership and permissions in Finder → Get Info. Rerun the storage check. Avoid changing permissions across the drive. |
| Too little space | Run `df -h .` and compare free space with the plan. Use a larger drive if needed. |

## Non-destructive diagnostics

```sh
bash bootstrap.sh plan
bash bootstrap.sh developer-tools
bash bootstrap.sh storage-check
bash bootstrap.sh doctor
```

The storage probe uses temporary files. If Git or Make is missing, [check Apple’s tools](OFFLINE_REBUILD.md#before-git-or-make-on-a-new-mac) before using Make.

## Resume setup

If a download stopped, reconnect to the internet and run `bash bootstrap.sh setup-online` again in the same folder. It checks for installed tools and completed models. Leave existing files in place. A uv warning about copying instead of linking can be harmless if setup completes.

If `frontend/dist/index.html` is missing, verify and extract the [release archive](../GETTING_STARTED.md#2-put-the-project-on-the-ssd) into a separate empty folder. A source checkout alone lacks the compiled interface. For a missing Python environment, use the [runtime guide](OFFLINE_REBUILD.md).

## Reopen a session

If the session ended, restart the [launcher](../GETTING_STARTED.md#5-open-the-app) and open its new address on the same Mac. Close the old tab. If the port is busy, identify the listener before taking action. Leave unrelated services running.

## Catalog recovery

After reconnecting, restart Offline Kit. On Home, choose **Retry library**. For a missing or outdated catalog, this runs the local indexer and refreshes Home.

If that fails, confirm the drive and run `make index-stats` after setup. If the database is unreadable, a path is unsafe or the index directory or catalog is a symbolic link, stop. Keep the database and source files for review.

For a missing catalog on a verified drive, rebuild and verify the index.

```sh
make index
make index-verify
```

Search for a phrase you know. A filename alone can mean the file has no extractable text or exceeds an extraction limit. Check [search coverage](knowledge/search.md). For optional semantic search, check `make semantic-status` and the [embedding model requirements](ai/models.md).

## Check Chat

If Search works but Chat is unavailable, [check Ollama and its models](OFFLINE_REBUILD.md#start-ollama). Inspect a busy model port with `lsof -nP -iTCP:11435 -sTCP:LISTEN`. The Mac’s own Ollama service can stay on 11434. If memory pressure rises, close other demanding applications.

If Chat reports no matching content, search for the words in the source. Confirm the passage and edition before asking again. Compare the citation with the original. Ordinary `make chat` on a provisioned development setup skips catalog retrieval.

## Eject a busy drive

Close files and apps using the drive. A Terminal window can keep a folder open. Open a new window in your home folder, close the old one and [retry safe removal](../GETTING_STARTED.md#safe-shutdown-and-removal). If the model service is still stopping, wait and try again. Never force eject a busy drive.

## Diagnostics

[Check the drive and runtime](#non-destructive-diagnostics) before exporting a report.

## Make a good bug report

If your build includes **Settings → Diagnostics & support**, choose **Create support report**. Read the preview. You can exclude recent events. Choose **Export report** to save `offline-kit-support-report.json` locally. You decide whether to send it. Create a new preview after ten minutes or a workspace change. **Clear diagnostics** resets the diagnostics store after confirmation. Exported copies remain separate.

If the app won’t start, use the checks above. Include your release, Mac model, memory, macOS version, connection state and the steps that failed. Use a synthetic example. Remove private paths, volume IDs, credentials, prompts and document text. Keep raw logs and conversation databases private.
