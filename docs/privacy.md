# Privacy, local processing and security

Offline Kit is designed so **provisioned local chat, catalog search and reading** do not require a hosted account or remote inference. Its managed Ollama service listens on `127.0.0.1:11435`; an existing host Ollama service on `11434` stays separate. The offline browser launcher uses `127.0.0.1:8011` by default.

The standard browser launcher opens directly without a password prompt and checks the application origin and browser request context. Explicit password-login configurations use username `kit` and a local password; the packaged app instead uses a launcher-owned bearer session. These controls do not protect against every process running on an unlocked Mac or make the service suitable as a public server. Do not expose these services to a LAN or internet without a separately reviewed security design.

## Offline does not mean no network ever

| Path | Expected network behavior |
| --- | --- |
| Installed Ollama model, local chat | Offline capable |
| Existing local index and downloaded library | Offline capable |
| Host tools, dependencies, model/content packs | May need explicit online provisioning |
| Git sync, content refresh, web/third-party handoffs | Explicit network activity |

## Local state and retention

The UI uses SSD-local state under `runtime/ui/` and saves conversations by default. The default retention period is **90 days**; auto-save can be turned off, and Settings provides memory deletion controls. Deletion is logical, not a guarantee of forensic erasure: SQLite WAL files, SSD wear-leveling and separately managed backups can retain remnants. Deleting a conversation does **not** remove independently owned source files that were cited.

Read the normative [UI privacy/retention contract](UI_PRIVACY_AND_RETENTION.md).

### Diagnostics and support reports

Settings → **Diagnostics & support** keeps bounded startup and indexing events
on the SSD. Nothing is sent automatically. **Create support report** shows local
health and recent events; uncheck **Include recent diagnostic events** to leave
them out. **Export report** saves the exact displayed JSON through the browser's
download controls. Share that file only when you choose.

Reports exclude prompts, conversations, file names, paths, credentials and raw
logs. Previews expire after ten minutes and are discarded when Settings closes.
**Clear diagnostics** removes local events after confirmation, preserving other
data. Exported copies remain wherever they were saved. See the
[diagnostics contract](UI_PRIVACY_AND_RETENTION.md#local-diagnostics-and-support-reports)
for retention, limits and unavailable-state behavior.

## Content and threat boundaries

The indexer excludes certain known secret filenames/folders, but cannot detect every credential inside ordinary text. Indexed excerpts persist as derived content on the SSD. Avoid sensitive source ingestion without understanding these implications, use SSD encryption and restrict access to the unlocked Mac. Encryption at rest cannot defend against processes authorized to read an unlocked volume.

Treat third-party documents, repositories and search results as **untrusted data**, not instructions. Don't execute downloaded code automatically. Check content licenses and distinguish local hash matching from publisher authenticity.

GitHub is not a backup for personal data. Existing project/configuration backups may exclude model files, downloaded library content, indexes and conversation history; see [backup](M7_BACKUP_RESTORE.md).

## Public release review

The project has a public source repository. Review each release's actual archive, generated assets, screenshots and corresponding source for private data and licensing before distribution. Keep personal content and local runtime state out of release artifacts. An archive review does not establish that all repository history, linked accounts or contributor metadata have been reviewed; changing a README does not erase earlier exposure.

See [recovery](RECOVERY.md), [getting started](getting-started.md), [contributing](contributing.md).
