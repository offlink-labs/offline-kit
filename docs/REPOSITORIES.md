# Repository library contract

**Status:** Accepted product direction; this contract is normative and does not by itself imply complete implementation. See the [milestone plan](REPOSITORY_IMPLEMENTATION_PLAN.md) for the current implementation and acceptance state.

This contract extends the existing **Library → Repos** experience. Repository acquisition is separate from the downloadable document and media packs. Reuse the existing SSD roots, Git manager, local catalog/index, and job infrastructure where possible. Do not create a second repository store or place Git checkouts in the v3 downloadable-asset schema.

## Existing boundaries

- Managed repositories remain in `knowledge/repos/`, `repositories/`, or `projects/`, according to the current application contracts. A new `content/repositories/` root is not introduced.
- `config/repositories.json` remains the version-controlled source registry for configured Git repositories. Curated starter-pack metadata belongs with that registry or a directly integrated extension of it; acquisition-specific user state belongs in the local catalog, not in version-controlled configuration.
- The existing SQLite catalog and FTS index remain the search path. Add repository identity and lifecycle metadata through a migration instead of establishing a parallel index.
- A repository added to the SSD is a separate project. It is never merged into the OFFLINE-KIT application repository. When a VS Code or Zed handoff is implemented, it must require an explicit user action, open only the managed folder, and never run repository code or install the editor.
- The current content catalog is for licensed, versioned downloadable assets and documents. Do not represent Git repositories as ordinary file-pack assets to bypass its rights, attribution, version, or hash requirements.

## Acquisition choices and meaning

Present these as separate actions in **Library → Repos**:

| Action | Contents copied | Git metadata | Source remains untouched |
|---|---|---|---|
| Clone Git repository | The requested commit/ref; a local Git clone gets committed content only | Preserved in an independent working tree; no shared objects or external alternates | Yes |
| Copy working files | A snapshot of selected current files, including modified and untracked files | Omitted by default; copying does not promise Git history or future Git updates | Yes |
| Import files | Selected files copied as ordinary managed library content | Not applicable | Yes |

For local Git sources, explicitly explain that Clone excludes uncommitted and untracked files; offer Copy working files for those. Linked worktrees and sources dependent on external Git storage are unsupported in the initial flow and must receive actionable guidance. Record local source paths only as private local provenance; never put raw paths into version-controlled manifests, telemetry, exported metadata, or AI context by default.

For new public URL clones, use a shallow clone by default to bound storage and disclose that history is limited. A full-history choice may be added when safe and supported. Curated installs must resolve to an immutable pinned commit and verify `HEAD` against that pin before the repository becomes ready. Preserve the original remote as `origin`; keep any local source path separately as private provenance. Do not silently substitute an archive, mirror, fork, or generated content.

The first manual-clone alpha accepts canonical HTTPS repository URLs from GitHub, GitLab, Codeberg, and Bitbucket. Reject SSH, HTTP, embedded credentials, ports, query/fragment suffixes, issue/file URLs, and other hosts. Resolve the selected host to public IP addresses before connecting; disable redirects and non-HTTPS Git protocols, use a clean non-interactive Git environment with no inherited global/system config or credential helpers, and set an inert hooks path. Shallow clone without tags or submodules; skip LFS smudge and dependency setup. An optional server-side commit pin must be a full object ID and the resulting `HEAD` must match it. The first UI exposes URL clone without a pin field; curated pinned installs remain REP-06.

Manual remote clones are capped at 2 GB and 100,000 files with a three-minute timeout and same-volume staging. Measure storage including `.git`. In-progress staging and publication markers stay hidden from the repository browser. Publish only after origin and `HEAD` validation and after recording the repository in the existing `index/catalog.sqlite` repository metadata table. This metadata table extends the existing local catalog; it is not a second database or index. A verified clone stays browseable when indexing fails.

## Snapshot exclusions and safety

The working-files snapshot excludes `.git`, dependency environments and caches, build outputs, and recognizable secret material such as `.env*`, private keys, and credential files. Exclusions are previewed before the copy and reported afterward. These filename and extension rules are heuristics, not complete secret detection; explain that limitation. Never allow an explicit include choice to override known secret-file exclusions.

Copy and index exclusions are separate policies. A Git clone keeps its tracked source files intact, including sensitive-looking tracked files, while indexing excludes known secret patterns by default. Copying does not use Git ignore rules as the only inclusion rule because users may need untracked or ignored working files.

Never dereference symlinks. The initial snapshot flow skips symlinks and special files and reports them; browsing and indexing also enforce containment. Preserve relative paths and executable bits where supported. Reject traversal, source/destination overlap, unsafe path resolution, case-insensitive name collisions, and any destination outside the guarded mounted SSD. Handle duplicate names with an explicit open-existing or keep-another-copy choice; never overwrite silently. Use unique staging on the destination volume, publish only after a successful copy/clone, and clean up only the operation's own staged output after failure or cancellation.

Do not execute repository code, install dependencies, initialize submodules, or trigger Git LFS downloads during acquisition. A folder copy has size and entry-count limits, free-space checks, visible cancellation/progress, and recoverable failure behavior. Clones retain repository files; indexing filters binaries, generated files, caches, secrets, oversized files, and external symlinks.

## Catalog, jobs, and detail UI

Every acquired repository receives a stable local identity and a root-relative managed path. Keep acquisition and indexing state distinct. Record source kind, sanitized remote provenance or private local provenance, requested ref, resolved commit, measured bytes, acquisition time, and errors in the existing local catalog/state system. Paths must remain valid when the SSD mount point changes.

The remote URL clone alpha uses typed jobs with IDs, progress, cancellation and retryable failures. Existing local discovery/copy remains synchronous and does not satisfy the lifecycle contract; local Git/folder/file acquisition is not supported as a completed alpha flow until REP-03 and the remaining job lifecycle work pass. A successfully acquired remote repository remains browseable even if indexing fails; offer indexing retry. Restart reconciliation for interrupted staging remains REP-07.

### First Repos alpha

The bounded first alpha is the manual public HTTPS clone-to-local-use journey: submit a URL in Library → Repos, acquire and verify the clone on an existing SSD root, browse it, index it, search it, and ask local chat a question scoped to that repository with file citations. The UI keeps acquisition and indexing states separate. It discloses shallow history and never runs repository code, installs dependencies, fetches submodules/LFS, or runs hooks. A clone remains browseable when indexing fails.

This alpha does not make starter-pack candidates installable and does not advertise local folder/file imports as supported until their REP-03 snapshot and safety criteria pass. It does not imply update, removal, or full recovery support. The detailed acceptance gate is [REP-08](REPOSITORY_IMPLEMENTATION_PLAN.md#rep-08--repos-alpha-vertical-slice-and-acceptance); REP-02, REP-04, and REP-05 contain the implementation work it composes.

The Repos view distinguishes installed repositories from curated candidates with **On your SSD** and **Starter pack** views. **Add repository** offers Clone Git URL, Import local repository/folder, and Import files. **Find on this computer** remains discovery, not an import operation. Mockup sample names, descriptions, languages, sizes, and readiness badges are illustrative and must not be presented as verified catalog facts. A curated Starter pack view may show an entry as installable only after its source, immutable commit, license/asset rights, measured clone size including `.git`, and clean offline browse path have been verified. Unverified candidates are clearly unavailable, not installable. Pack installation is opt-in and retries only failed items.

Repository details expose browseable files, README preview, provenance, commit/ref, measured size, license status, and independent acquisition/index states. Offer repository-scoped local chat only after retrieval can enforce that scope and cite file paths/line ranges. Explicit **Open in VS Code** and **Open in Zed** actions are available only when the corresponding app is detected. Route each through a server-side allowlisted app key and managed repository identity; do not accept arbitrary paths or commands from the UI. Opening a folder never executes code, and the feature never installs either editor. Show Update, Reindex, Reveal, or Remove only when each operation is implemented and safe for that repository state.

Repository-scoped chat requires a ready repository and completed indexing. Retrieval adds a path-prefix predicate to the existing FTS query and excludes all other paths; receipt-wide metadata lookups are not available in repository scope. Scoped questions are transient and are not saved in conversation history until history records can retain and enforce the repository boundary after reopen. Recognizable credential files and credential directories are omitted from browse and index; filename filters are intentionally conservative and cannot detect every secret.

## Starter-pack release verification

The candidate list from the repository starter-pack proposal is not a verified or enabled catalog. Before any entry is shown as installable, maintainers must record:

1. The original upstream URL and owner, checked against the exact repository being cloned.
2. An immutable commit and a successful clean clone whose resolved `HEAD` matches it.
3. License and redistribution review for the repository files and bundled assets/data, with attribution evidence.
4. Measured storage use including `.git`; do not infer it from source line counts or GitHub metadata.
5. A review of browse/index behavior and any advertised run guidance. Do not execute the repository as part of verification.
6. Offline access after acquisition, including restart and SSD remount behavior.

Do not invent the proposed `tiny-search` or `sensor-lab` URLs before those projects exist and are reviewed. Chinook remains disabled until its bundled data and asset rights are resolved in addition to checking its repository license. A license label or public source URL alone is not release evidence.

## Updates and removal

Updates are explicit and network-bound. A remote tracking checkout updates only when clean and fast-forwardable. Dirty, diverged, or detached checkouts are blocked with guidance; never reset, force checkout, auto-stash, merge automatically, or overwrite user edits. Curated pack changes are explicit and pinned; update by acquiring a separately verified copy or by a safe clean-tree upgrade. Local-origin Git updates require that source to be available; snapshots have no Git update operation.

Removal confirms the managed destination and measured reclaimed bytes, warns about dirty repositories and user-created files, cancels active jobs safely, and removes only the managed checkout plus its catalog/index records. It never deletes the original local source. A missing SSD mount is unavailable storage, not a removal request.

## Implementation sequence

See [repository milestones](REPOSITORY_IMPLEMENTATION_PLAN.md). The first vertical slice is **public Git URL → acquire → browse → index → repository-scoped chat**, followed by local acquisition and then the curated pack. This order does not authorize unverified candidate display, code execution, or changes to existing CLI semantics.
