# UI privacy, memory, and retention contract

**Status:** Approved design contract for M6 implementation.  
**Scope:** The localhost browser UI. This contract does not change catalog
provenance, source files, or existing CLI retention behavior.

## Privacy defaults

The UI is account-free and local-first. It does not use cloud sync, hosted
authentication, analytics, telemetry, or third-party credentials. Browser
`localStorage`/IndexedDB may retain only non-sensitive presentation preferences,
such as sidebar state, color/contrast choice, and text-size preference.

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

All sensitive UI state is confined to the validated, expected mounted SSD root
under `runtime/ui/` and is excluded from Git. The implementation uses a single SQLite database such as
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
- Browser storage contains presentation preferences only; no prompt text,
  citations, account token, or source content. Chat/history API responses set
  `Cache-Control: no-store`, and browser/cache/crash/log inspection confirms
  no retained prompt or response text.
- Backup planning excludes UI memory by default and clearly labels the optional
  encrypted category.

## Reading state (v1)

EPUB/MOBI progress, bookmarks and per-book appearance settings are saved in
`runtime/ui/state.sqlite`, independently of Auto-save conversations. They obey
the global retention period and are included in Delete memory. They never
modify ebook files or enter browser localStorage. See [reader details](ui/READER.md).

## Music

Playlists and favorites are explicit library edits saved in the SSD's UI database. They survive retention cleanup, Clear listening history, Delete memory and Reset settings. Auto-save controls listening history and playback checkpoints. History expires according to the global retention period. Clear listening history removes listening events. Delete memory also clears the saved queue and position. Both actions invalidate older writes so an open tab cannot recreate cleared activity by retrying a pending request. Music leaves original recordings untouched.
