# Local repository browsing and import

Library → Repos lists directories with a `.git` directory or file directly from
`knowledge/repos/` beneath the configured SSD root by default. **See more**
includes `repositories/` and `projects/`. In both scopes, source files must match
the shared Repos format contract. Select a repository to browse folders and preview common source files.
Repository browsing does not require a catalog refresh.

**Find on this computer** scans an entered folder on the computer running the
service (`~` starts at its home). Scans skip dependencies, caches, hidden folders
and macOS Library directories. Permission failures and limits are reported.
Limits: five seconds, eight levels, 20,000 directories, 500 repositories. Choose
a narrower folder when results are incomplete.

**Copy to SSD** copies the selected folder to `knowledge/repos/<chosen-name>`.
Git history, uncommitted files, ignored files and local secrets are preserved.
No Git command, hook, repository code or remote service is invoked. Existing
destinations are never replaced. Limits: 2 GB, 100,000 entries, 64 MiB free-space
reserve. Keep the source idle while copying. Ordinary failures clean up only the
new destination. Process interruption can leave a `.copy-in-progress` folder;
such repositories are hidden from discovery and indexing pending manual recovery.

Copying rejects linked worktrees, symlinks, special files and external Git object
storage. This is a self-contained folder copy, not Git cloning or synchronization.
Discovery tokens expire after 30 minutes or another scan. Previews are limited
to 64 KB; Git internals and known credential filenames are hidden. Filename
filtering is not exhaustive secret detection. Use Catalog maintenance to index
copied files for Search.

Shared indexing/preview formats now include Java, Kotlin, C#, F#, Ruby, PHP,
Lua, R, Julia, Scala, Dart, Elixir, Erlang, Haskell, Clojure, shell variants,
C/C++ headers, JS module variants, Vue/Svelte, GraphQL, Terraform and common
configuration files, alongside the existing Python/JS/TS/Go/Rust/Swift support.

## Verification

- `python3 -m unittest discover -s tests -p test_repository_browser.py -q`:
  11 passed against temporary host/SSD folders.
- `python3 -m unittest discover -s tests -p 'test_web*.py'`: 42 passed.
- `python3 -m unittest discover -s tests -p 'test_index*.py'`: 29 run, one optional
  PDF dependency skip, no failures.
- TypeScript and Vite production build passed with existing local dependencies;
  Vite retains the existing large-map-chunk advisory.
- Headless Chromium, disposable authenticated loopback fixture: SSD folders,
  Java preview, discovery, copy and refresh passed. External requests blocked;
  no JavaScript errors or overflow at 1440, 768 and 390 px.

No real repositories were imported or provisioned runtime replaced. Physical
remount and target-M1 acceptance were not performed for this slice.
