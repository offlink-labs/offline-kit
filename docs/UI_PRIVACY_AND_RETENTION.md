# UI privacy, memory, and retention contract

**Status:** Approved design contract for M6 implementation.  
**Scope:** The localhost browser UI. This contract does not change catalog
provenance, source files, or existing CLI retention behavior.

## Privacy defaults

The UI is account-free and local-first. It does not use cloud sync, hosted
authentication, analytics, remote telemetry, or third-party credentials. Local
diagnostics and explicit support-report exports are described below. Browser
`localStorage`/IndexedDB may retain only non-sensitive presentation preferences,
such as sidebar state, color/contrast choice, and text-size preference. Packaged
launchers also use a sensitive sessionStorage credential; its restoration and
revocation rules are defined in [credential lifetime](#packaged-launcher-credential-lifetime).

Chat history is saved locally by default. The single global retention setting is
**90 days** by default. It governs saved conversations and messages,
conversation-owned artifacts/attachment copies, recent-item history, user
activity records, and operational-log rotation. It does not delete catalog
records, source provenance, indexed source files, personal projects, or an SSD
file merely cited by a conversation.

`retention_days` is an integer from 1 through 3650, measured from UTC
timestamps; `0` is not a retention value. Session-only behavior is selected by
turning auto-save off. Deletion is immediate logical deletion from the UI state
store, not a promise of forensic erasure: SQLite WAL/journal files, SSD
wear-leveling, and separately managed backups can retain remnants.

## SSD-local state model

Saved UI content and activity are confined to the validated, expected mounted
SSD root under `runtime/ui/` and are excluded from Git. The packaged launcher
credential is held separately in browser sessionStorage and may also survive in
browser-managed restoration files. The implementation uses a single SQLite database such as
`runtime/ui/state.sqlite` plus per-conversation artifact directories such as
`runtime/ui/conversations/<conversation-id>/`. No browser-cloud synchronization
is allowed.

| Record | Minimum fields | Retention behavior |
| --- | --- | --- |
| `settings` | singleton ID, `auto_save`, `retention_days`, optional display name, timestamps | Retained until reset; not governed by history retention |
| `runtime_preferences` | installed default model and registered application paths | Local UI preferences retained until reset; no chat text |
| `conversations` | opaque ID, title, created/updated/expiry timestamps, selected model | Expires under the global retention setting when auto-save is on |
| `messages` | opaque ID, conversation ID, role, text, local citations, model/version, timestamp | Expires with its conversation; do not duplicate cited source text |
| `conversation_artifacts` | opaque ID, conversation ID, SSD-relative artifact path, kind, timestamp | Conversation-owned copies only; expires with its conversation |
| `recent_activity` | opaque ID, canonical item ID/path reference, action, timestamp | Expires under the global retention setting |
| `user_activity` | opaque ID, minimal action metadata, timestamp | Expires under the global retention setting; no full prompt or source text |
| operational logs | timestamp, component, redacted event/error code | Rotate under the global retention setting; do not store prompt text, credentials, or full sensitive paths |

References in a message point to canonical catalog items or SSD paths. They are
not ownership claims and must never cause those source materials to be deleted.

## Settings and deletion controls

Settings expose one global **Memory retention** control (default: 90 days), an
**Auto-save conversations** toggle (default: on), optional display-name
preference, **Change memory**, **Delete memory**, and **Reset local settings**.

- Reducing or changing retention requires an accessible confirmation dialog and
  immediately purges every now-expired governed record and its owned artifacts.
  Increasing retention cannot restore records that have already been purged.
- **Delete conversation** is scoped to the selected conversation. Its
  confirmation names the conversation and states that saved messages,
  conversation-owned files, and links saved by that conversation are removed;
  it also states that referenced SSD source materials remain.
- **Delete memory** requires confirmation and immediately removes every saved
  conversation, message, conversation-owned artifact, recent-item record, and
  user-activity record. It preserves display/preferences and operational logs.
- **Reset local settings** resets UI preferences (including display name, auto-save, retention, selected model and application path overrides) only; it must not silently
  delete conversations or source content.

When auto-save is off, a chat is session-only: its messages, citations,
conversation-owned artifacts, and chat/recent activity are not written to
persistent UI memory. Operational diagnostics for downloads/indexing remain
available, but must remain redacted and subject to the same retention setting.
Turning auto-save off does not delete existing saved history; it remains until
expiry, per-conversation deletion, or Delete memory.

“Links saved by a conversation” means its local citation/reference records;
it never means the target file, catalog entry, or external URL is deleted.

The UI sends `Cache-Control: no-store` for chat/history responses and must not
write prompts, responses, citations, or artifacts to browser caches, crash
reports, or operational logs.

## Cleanup and failure behavior

Cleanup runs at UI startup, immediately after a confirmed retention change,
and before showing retained history. There is no hidden background network or
cleanup daemon.

Cleanup serializes retention changes, conversation writes, and deletion. It
first identifies only expired UI-owned records and persists a local deletion
intent. It then removes only application-created copies confined to
`runtime/ui/conversations/<opaque-id>/`, validating each ancestor with
`lstat` and rejecting symlinks, before committing deletion of the associated
database rows. Source-file paths and catalog records are excluded by
construction. A failure leaves an internal retry marker while the conversation
remains inaccessible in the UI, shows a plain-language local error, and never
broadens deletion scope. UI actions must use opaque IDs, validated
SSD-relative paths, and argument-safe launches; no user-controlled path is
passed through a shell.

## Backup and export

M7 backups exclude conversations, UI activity, conversation-owned artifacts,
and UI logs by default. A future backup UI may offer them as a separate,
explicit encrypted category. It must show their sensitivity and retention
scope before inclusion. This exclusion cannot control Time Machine or other
external backup products; users manage those independently. Export is not part
of M6 unless it can preserve the same local-only and explicit-user-action
guarantees.

## M6 acceptance tests

- Default settings create an auto-saved local conversation with a 90-day expiry
  and no network request.
- Auto-save off keeps chat data only in memory; closing the session leaves no
  conversation, recent-chat item, or artifact record.
- Retention validates UTC timestamps and its allowed range; auto-save off does
  not delete previously saved history, and a later retention increase cannot
  restore purged records.
- A confirmed retention decrease immediately removes all expired governed data,
  including owned artifacts, while preserving catalog rows and cited SSD files.
- Canceling any confirmation changes nothing.
- Confirmed per-conversation deletion removes only the selected conversation
  and its owned artifacts; cited SSD materials and other conversations remain.
- Confirmed Delete memory removes all UI memory categories but preserves
  preferences and operational logs; Reset local settings preserves memory.
- Startup cleanup retries an interrupted UI-owned deletion without touching an
  out-of-scope path; traversal/symlink attempts fail closed. Concurrent
  save/delete/retention-change requests serialize safely.
- Browser storage contains presentation preferences and, for packaged launchers,
  the launcher credential; no prompt text, citations, third-party account token,
  or source content. Chat/history API responses set
  `Cache-Control: no-store`, and browser/cache/crash/log inspection confirms
  no retained prompt or response text.
- Backup planning excludes UI memory by default and clearly labels the optional
  encrypted category.

## Reading state (v1)

EPUB/MOBI progress, bookmarks and per-book appearance settings are saved in
`runtime/ui/state.sqlite`, independently of Auto-save conversations. They obey
the global retention period and are included in Delete memory. They never
modify ebook files or enter browser localStorage. See [reader details](ui/READER.md).

## Local diagnostics and support reports

Settings → Diagnostics & support records backend start/stop and web indexing
outcomes locally, independently of conversation auto-save. Records contain only
UTC time, predefined component/event/severity codes and optional bounded elapsed
milliseconds. There is no arbitrary message or metadata field. Invalid records
read from disk are never included in a report.

The separate store lives under `runtime/ui/diagnostics/`, outside conversation
data. It retains up to 2,000 events and 512 KiB per file; the atomic replacement
and current file together are bounded to 1 MiB, plus an empty lock file. It uses
no SQLite journals. Expiry follows the global retention setting (90 days by
default), applied on startup, event writes, report reads and settings changes.
No background cleanup daemon is added. An idle or stopped app performs cleanup
the next time one of those operations runs. Busy/unavailable storage can drop
events; diagnostics are best-effort, not a complete audit trail. Unsafe paths,
workspace replacement and corrupt data fail closed without exposing raw errors.

Create support report captures a fixed local health snapshot. Reports include
report/schema time and version, application mode, OS version and architecture,
rounded storage capacity, catalog/model availability, and optional recent
diagnostic events. A build identifier is currently explicitly `not_recorded`.
Packaged features that are not enabled are labeled accordingly, not as failures.
The report never includes prompts, answers, queries, filenames, paths, personal
identifiers, custom model names, credentials, source content, raw logs or database
copies. It may perform the existing bounded loopback model probe in development
mode, but never starts a service, downloads data or contacts a remote endpoint.

Preview is held only in component memory for up to ten minutes or until discarded
or the Settings view closes. The full JSON is visible, including all selected
events. Export saves those exact displayed bytes through the browser download
controls; it neither recollects data nor attaches hidden files. No upload endpoint,
automatic sharing, persistent browser report cache or reconnect queue exists.
Preview requests require local authentication, same-origin CSRF validation and
no-store responses. Reports are capped at 1 MiB in the UI.

Clear diagnostics requires confirmation and removes diagnostic events only;
Delete memory continues to preserve them. Exported copies belong to the user and
are outside application retention/deletion. Existing raw CLI/Ollama logs are not
imported, exported, rotated or cleared by this feature. Native startup-failure
reports, a standalone CLI exporter, broader event coverage, RAM/build metadata
and native save-dialog verification remain follow-up work.

## Music

Playlists and favorites are explicit library edits saved in the SSD's UI database. They survive retention cleanup, Clear listening history, Delete memory and Reset settings. Auto-save controls listening history and playback checkpoints. History expires according to the global retention period. Clear listening history removes listening events. Delete memory also clears the saved queue and position. Both actions invalidate older writes so an open tab cannot recreate cleared activity by retrying a pending request. Music leaves original recordings untouched.

## Packaged launcher credential lifetime

`offlink.launcher.session` is an origin/tab-scoped bearer credential in sessionStorage. Browser session restoration can persist and recover it, including older snapshots. Do not describe it as guaranteed memory-only storage or treat browser quit, tab close or crash as logout.

A successful one-time handoff exchange atomically replaces all earlier credentials for that backend. Creating a pending link does not revoke an active credential. Explicit **Sign out** requires a valid credential, POST and the exact backend origin. Authorization and revocation occur under the same session lock: stale or invalid requests cannot revoke a newly exchanged credential. Successful sign out clears the active credentials and pending links without closing the backend; a later Open library action can create a fresh session.

The UI waits for server confirmation before removing its tab credential and leaving the workspace view. Network or server failure is not reported as successful logout. A newer credential written to that tab while logout is pending must not be removed by the older response. If storage becomes unreadable or cannot be cleared after confirmed revocation, the UI still leaves the workspace view. The backend also rejects expired credentials after eight hours and clears authority on shutdown or workspace invalidation. Revocation blocks subsequent authorization, not requests already authorized or background jobs already running.

Other browser tabs, session-restoration files and backups can retain invalid copies. No secure erasure is promised. Presentation preferences and saved library data remain. Browser restart qualification and the exact-candidate privacy gate stay separate from fixture regression results; the unpublished RC3 archive retains its original behavior.
