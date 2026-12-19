# Manage your private data

Once the required models and files are installed, local search, reading and model inference can run without an internet connection. Keep the drive encrypted and lock your Mac when you leave it. Anyone able to read an unlocked drive may also be able to read its documents and saved state.

## Offline does not mean no network ever

Initial setup downloads software and models. Pack installation, catalog refresh, Git sync and optional online handoffs can contact external services. Review the source and transfer before continuing. An offline-capable feature does not establish that every process on your Mac stays disconnected.

[Search the web](knowledge/search.md#search-the-web) sends the entered query to
Google in a new tab when you select it. Local search does not require that action.
Keep private document text out of a web query unless you intend to share it with
the external service.

The kit’s browser service normally uses `127.0.0.1:8011`, and managed Ollama uses `127.0.0.1:11435`. An existing host service on 11434 stays separate. The standard launcher opens directly on the same Mac and checks browser request context. Configured password login and packaged launcher sessions have separate credentials. Keep these services local to the Mac.

## Local state and retention

| Data | What to expect |
| --- | --- |
| Documents and model files | Kept on the drive until you manage them. Clearing app memory leaves source files in place. |
| Search index | Can contain excerpts from your documents. Filename filtering cannot catch every secret inside ordinary text. |
| Conversations and activity | Stored under `runtime/ui/`. Conversation auto-save starts enabled, with a 90-day retention setting. |
| Private backup | Metadata scope includes selected configuration and projects, which may contain credentials and Git history. Explicit [workspace scope](RECOVERY.md#back-up-and-restore-workspace-data) also includes private app history, settings, content and models. Restore requires acknowledgement that older private data can return. |
| Exported support report | A separate file saved by your browser. Local retention and clearing do not remove exported copies. |

Use Settings to turn off conversation auto-save or change retention. Turning off saving does not erase older conversations. Delete a conversation or use the memory deletion controls for existing history. Clearing memory also removes saved translations and reading state. Resetting settings is a separate action.

Deletion does not guarantee forensic erasure. Database journals, SSD storage and separate copies can retain remnants. Restoring an older copy can restore older data. Review it before using it.

The [retention contract](UI_PRIVACY_AND_RETENTION.md) records the implementation rules.

### Diagnostics and support reports

If your build includes **Settings → Diagnostics & support**, create a report and read its preview. Uncheck **Include recent diagnostic events** to omit events, then export the displayed JSON. Nothing is uploaded automatically. Share only the copy you intend to send.

Reports use predefined fields and exclude prompts, conversations, filenames, paths, credentials, custom model names and raw logs. Events cover startup, shutdown and indexing. Storage is limited to 2,000 events and 512 KiB per event file. Events follow the retention setting. Preview access expires after ten minutes or a workspace change. **Clear diagnostics** requires confirmation and leaves other data intact.

## Content and threat boundaries

Review sensitive files before indexing them. Treat downloaded documents and repositories as untrusted material. Check sources and licenses before executing code or copying content. A matching checksum verifies bytes against that checksum. It does not establish who published them.

## Public release review

Each release needs its own archive privacy review. That review does not establish that all Git history, accounts or external copies have been reviewed. See [safe support reporting](troubleshooting.md#make-a-good-bug-report), [recovery](RECOVERY.md) and [setup](../GETTING_STARTED.md).

For process and browser capture requirements, see [review captured network observations](testing.md#review-captured-network-observations). Automated fixture checks do not replace that review.

## Packaged browser sign out

In the packaged app, use **Settings → Browser session → Sign out** to revoke browser access to the open workspace. A successful sign out invalidates all current browser credentials and pending sign-in links for that backend, then clears this tab's credential when browser storage permits. The signed-out page confirms the server response. If confirmation fails, retry or quit Offline Kit; closing the browser alone does not confirm revocation.

A successful new **Open library** handoff replaces earlier browser credentials. Older tabs and restored browser snapshots must sign in again. Authorization also expires after eight hours and ends when the backend closes or the workspace becomes invalid. Requests already authorized may finish; sign out does not stop downloads, delete saved content or eject the drive.

Browsers can restore sessionStorage after a normal quit or crash, including an older credential. Browser close is not logout. Other tabs and browser-managed copies may retain invalid bytes after revocation; clearing the current tab is not secure erasure. These rules apply to packaged launcher credentials. CLI password sessions retain their separate controls.
