# OFFLINE-KIT v1.3.0 — Mac-first portable SSD workspace

For initial installation, supported storage and recovery from onboarding errors, see the [onboarding guides](docs/onboarding/README.md).

**Mapping direction accepted — 2026-11-15:** The [Maps roadmap](docs/maps/README.md) adopts a Protomaps/PMTiles + MapLibre viewer with global overview, optional regional detail and separate search/routing capabilities. MAP-01 is implemented for review; target-M1 acceptance and later capabilities remain pending. The established mapping workflow remains the [M4 local query workflow](#offline-maps-and-travel-records).


Designed for an Apple Silicon Mac with macOS 14+ and a USB-C SSD named `OFFLINE-KIT`. Core commands run from the SSD, while applications (Git/Homebrew/uv/Ollama/VS Code or Cursor) run on macOS. Models, development files, Python environments and library resources live on the SSD.

## First run

For an already provisioned SSD on the M1, use the [normal browser launcher](#typical-maintenance) and [Bash eject command](#stop-services-and-eject-the-ssd). They do not require Command Line Tools. The `make` commands below are development/setup conveniences; on a Mac without developer tools, Apple's `make` can trigger an installation prompt before toolkit code runs.

Before setup or rebuilding on a new Mac, check developer tools **without Make**:

```sh
bash /Volumes/OFFLINE-KIT/offline-kit/bootstrap.sh developer-tools
```

Use the actual checkout path if different. This checks that the selected Git and
Make work and gives compatible staged-installer instructions or Apple's simple
online installation command. Follow [Git and Make setup](docs/COMMAND_LINE_TOOLS.md)
if tools are missing, then rerun the check. Do this before the `make` examples.

**CAUTION: Formatting erases the drive.** In Disk Utility, select the physical SanDisk disk and Erase with Name `OFFLINE-KIT`, APFS (Encrypted), GUID Partition Map. Keep your encryption password safe. No included script formats disks or deletes user projects.

Extract **the contents** of the ZIP into the root of the mounted drive, so `Makefile` and `bootstrap.sh` are `/Volumes/OFFLINE-KIT/Makefile` and `/Volumes/OFFLINE-KIT/bootstrap.sh`.

```sh
cd /Volumes/OFFLINE-KIT
bash bootstrap.sh plan
bash bootstrap.sh setup-online
bash bootstrap.sh doctor
make library-list
make library-plan PACK=programming
make library-download PACK=programming
make index
make search Q='Python'
```

Download an OSS repository only after inspecting the source and license:

```sh
make repos-status
make repos-update
make index
make search Q='Graphify'
```

Then disconnect Wi-Fi and test:

```sh
make setup-offline
make chat
make offline-test
make search Q='Python'
make stop
```

## Offline maps and travel records

Use [Custom area](docs/maps/CUSTOM_AREAS.md) in Library → Maps for worldwide PMTiles downloads. The app builds the selected area locally from Protomaps ranges. The legacy raw data commands below are independent of this viewer.

M4 map files are opt-in content and stay out of Git. After the reviewed regional
PBFs have been installed and converted with QGIS/GDAL, query them locally:

```sh
make maps-regions
make maps-query REGION=us-new-york-city Q=Manhattan
make maps-bbox REGION=uk-london WEST=-0.2 SOUTH=51.4 EAST=-0.1 NORTH=51.6
make travel-query COUNTRY=ES CITY=Valencia
make travel-status
```

Map output includes source, hash, edition, and ODbL attribution. It is a local
place lookup, not turn-by-turn navigation. Travel records are dated references:
the CLI excludes stale records and tells you when to refresh. For an immediate
emergency, use the displayed local short code only in the relevant jurisdiction
and confirm current official guidance before travel.

The desktop Maps viewer has a separate offline city/country gazetteer. A
prototype Lisbon named-point index can be imported from the fixed
`maps/imports/places-index/pt-lisbon/m4-2026-11-11/places.sqlite` path using
the Maps search panel. A separate Lisbon address-point package uses
`maps/imports/places-index/pt-lisbon-addresses/m4-2026-11-11-v2/places.sqlite`.
Review each displayed hash, space and ODbL information before installing;
removal preserves the import source. These indexes contain selected named
and street-numbered points, not complete address or POI coverage. See
[MAP-05 status](docs/maps/MAP_05.md) for the pinned source and open gates.
The Lisbon named-point package also offers a reviewed local v2 update from
`maps/imports/places-index/pt-lisbon/m4-2026-11-11-v2/places.sqlite`; updating
keeps the previous verified edition for an explicit rollback. Neither action
downloads data or establishes complete address coverage.

Use `Ctrl+D` or `/bye` (depending on Ollama version) to leave the chat. Run `make stop` **before unplugging/ejecting** the SSD.

## Personal Git projects

The root OFFLINE-KIT can be a Git repository, but downloaded content and `projects/` are ignored by its `.gitignore`. Each personal project in `projects/` should be a separate repository. Example:

```sh
make repo-add NAME=myproject KIND=personal URL=https://github.com/YOUR_USERNAME/myproject.git BRANCH=main
make projects-pull
make project-stage NAME=myproject FILE=README.md
make project-commit NAME=myproject MSG='Edit readme'
make project-push NAME=myproject
```

Merge only after switching manually into the clean target branch: `cd projects/myproject && git switch main`, then from SSD root `make project-merge NAME=myproject FROM=feature-x INTO=main`. Merges may have conflicts; resolve manually or `git merge --abort`. No automatic push, rebase, reset, or force push.

## Safety and offline scope

- `make plan`, `doctor`, `index`, `search`, `library-list`, `library-plan`, and `library-verify` don't require internet. `setup-online`, `repos-update` and `library-download` do.
- `setup-online` prompts before installing missing Homebrew; Homebrew may require Command Line Tools/admin approval. It installs only missing tools, and initializes the sample Python project under `projects/offline-lab` without overwriting its existing files.
- Ollama is launched only on `127.0.0.1:11435` with its `OLLAMA_MODELS` directory pointed to the SSD. The script declines to use a foreign Ollama process on that port, to avoid model-location surprises. The Ollama desktop app can stay open on its default port 11434.
- `setup-offline` can install missing Ollama from its reviewed staged ZIP after confirmation. Other tools and the SSD Python environment/models must already be provisioned. **It is not a complete fresh-Mac installer**; full rebuild acceptance remains separate.
- Launchers and core catalog/content/backup commands support alternate volume names below `/Volumes`, including paths with spaces. Recreate Python environments when paths, accounts or architectures change; see the [portability guide](docs/M7_PORTABILITY_RECOVERY.md#moving-to-another-mount-or-mac-user).
- `index.py` indexes bounded plaintext, Markdown, HTML, and safe text members in ZIP archives. With the SSD-local `pypdf` adapter installed, it also indexes PDF text with page markers; encrypted, malformed, oversized, and unsupported files are reported rather than treated as searchable. ZIM, video, map, and other unsupported binary formats remain metadata/filename-only. It excludes known secret filenames and dependency folders but **cannot guarantee** it won't copy secrets embedded in other files. Keep the SSD encrypted.
- Translation, semantic search, and cited answers are optional local adapters. Translation still defaults to Argos while the Bergamot sidecar is integrated and awaiting target-M1 acceptance; Bergamot's candidate covers only English↔Spanish. Adapters require explicitly provisioned local assets and never download or use hosted fallbacks. Semantic search requires pinned SSD-local embedding models, and `make ask` accepts only loopback Ollama and cites retrieved local sources.
- Git repo registry starts with REA and Graphify; those are downloaded, *not executed or installed*. Never run untrusted scripts without review.
- The starter content profile contains Python documentation, WHO/ICRC emergency-care guidance, a FEMA checklist, and a public-domain text. Map downloads are opt-in raw OSM extracts; translation, global-information, and media packs remain manual/placeholder choices. The bundled Kiwix source is disabled by default and requires an explicit enable flag plus review of its edition and storage budget.
- `library-verify` checks local SHA256 saved during transfer, not publisher authenticity unless you've added a trusted upstream SHA256 field.
- Nothing automatically starts after login. GitHub is source version control and not a backup for your non-Git data; make a separate copy of important content.

## Portable SSD-owned runtime

OFFLINE-KIT is deliberately **not** a Docker-first workspace. Docker Desktop would itself be a substantial Mac installation and would add image caches, Apple-Silicon image compatibility, networking and file-sharing concerns to an offline-first kit. A `.env` file is configuration only; it does not package or install dependencies.

Instead, the kit uses a small Mac-side tool layer and keeps portable, mutable assets on the encrypted SSD:

```text
/Volumes/OFFLINE-KIT/
  bin/             # SSD-local command shims
  python/          # uv-managed Python installations
  cache/uv/        # cached Python packages
  models/ollama/   # local model weights
  runtime/         # PID files and service state
  installers/      # staged, verified host-tool installers
  projects/        # personal source repositories
  knowledge/       # downloaded reference material
  index/           # rebuildable SQLite/FTS catalog
  logs/            # local logs
```

macOS still supplies the operating system, Command Line Tools and hardware integration. Git, `uv`, Ollama and an optional editor are host tools; the project does not promise that ordinary macOS applications can run entirely from an external drive without host installation. The goal is that a compatible Mac can be provisioned from staged artifacts on the SSD without fetching new software.

### Preparing the runtime while online

1. Install the minimal host tools required for the chosen profile: Git, `uv`, Ollama and, optionally, an editor.
2. Pin every Python project with `pyproject.toml` and `uv.lock`, then populate the SSD cache and interpreter store. Offline use must run with `uv sync --offline --frozen` (or its project equivalent), not an unconstrained dependency resolution.
3. Download the intended Ollama models and keep their storage at `models/ollama/`; verify local inference after disconnecting from the network.
4. Stage architecture- and macOS-version-compatible installers or package artifacts in `installers/`. For each artifact, record its version, upstream URL, license, architecture, supported macOS version and publisher checksum/signature evidence when available.
5. Select the OS-specific [offline rebuild inventory](docs/OFFLINE_REBUILD.md) and run its read-only plan/verify commands. The confirmed M1 on macOS 27.2 uses `config/provisioning-m1.json`; the default `make provision-*` commands retain the broader macOS 14+ baseline. Read [M7 provisioning evidence](docs/M7_PROVISIONING.md) before rebuilding; inventory readiness is separate from a clean-machine pass.
6. Run `make doctor` and `make offline-test` with networking disabled. Verify local search, Python imports and Ollama inference before relying on the kit away from internet access.

### Recovery on a compatible new Mac

1. Mount the encrypted SSD and use its actual checkout path. `OFFLINE-KIT` remains the canonical example; alternate volume labels below `/Volumes` are supported.
2. Install only the host tools from the staged, verified artifacts. Do not claim a fresh-Mac setup works offline unless those artifacts have actually been staged for that Mac architecture and macOS version.
3. Recreate Python environments from the locked project definitions and SSD package cache. Treat virtual environments and indexes as rebuildable because absolute paths and machine details can change.
4. Start the SSD-owned Ollama service, whose model store is `models/ollama/` and whose default bind address is `127.0.0.1`.
5. Run the offline validation commands before opening user projects or depending on the library. The [target M1 acceptance record](docs/TARGET_M1_ACCEPTANCE.md) records the completed M7 checks on the actual 8 GB Mac; a different device/OS still needs its own validation.

Keep runtime configuration in checked-in, non-secret example files (for example, `config/runtime.example.env`); ignore actual `.env` files and never require secrets for baseline local use. Docker may be useful for optional development or CI, but it is not the portability mechanism for this kit.

## Typical maintenance

```sh
make sync                 # GitHub fast-forward pulls + incremental local indexing
make sync-local           # No network use; only incremental indexing
make library-update PACK=programming
make index-stats
make doctor
```

For normal offline use on a provisioned Mac, start the already built UI from
any directory with one command:

```sh
bash /Volumes/OFFLINE-KIT/offline-kit/scripts/serve_ui_offline.sh
```

Open `http://127.0.0.1:8011/` and press Ctrl-C in that Terminal window to stop.
The launcher uses the SSD Python environment and compiled `frontend/dist` files;
it does not invoke `make`, Node/npm, Command Line Tools, or a network download.
If Ollama is missing, it offers one confirmed installation from the verified
staged ZIP into your home Applications folder, then starts it with the SSD
models. Existing apps are retained. See [automated offline Ollama setup](docs/OLLAMA_OFFLINE_SETUP.md).
It fails with an explanation if either staged runtime component is missing.
`make ui-build` is only for rebuilding frontend source on a provisioned
development Mac; `make ui-serve` remains available for development.

The browser searches catalog metadata, previews bounded text,
and offers named Kiwix/VS Code handoffs for supported items. The new Content
packs panel requires explicit confirmation before a network download; Catalog
maintenance starts a local index job. Local chat uses the configured loopback
Ollama service and can save conversations under `runtime/ui/` with a 90-day
default retention. Settings can disable saving or delete UI memory without
deleting cited source files. See [M6 acceptance](docs/ui/M6_ACCEPTANCE.md) for
the completed visual, accessibility, privacy and recovery checks.
[M7 M1 acceptance](docs/M7_M1_ACCEPTANCE.md) records the disconnected rebuild,
second-account, physical recovery and measured small-workload results. Warning
memory pressure and 629.13 MiB swap growth remain documented; runtime settings
are unchanged.

The staged provisioning and core offline flows passed on the recorded M1/macOS
27.2 target. This does not validate every downloadable source, larger libraries,
or a different Mac/OS combination.

For a separate, fully expanded local copy of the Python documentation, run:

```sh
mkdir -p knowledge/programming/python-3.12
unzip -n knowledge/programming/python-3.12-docs-html.zip -d knowledge/programming/python-3.12
make index
```

The index can search safe bounded text members directly from a ZIP, so extraction is optional. Before importing any third-party archive, verify its source and scan for secrets. The index stores text excerpts and has no access controls beyond the encrypted SSD and file permissions.

### Stop services and eject the SSD

On the M1 and other Macs, finish active AI work and run:

```sh
cd ~
bash /Volumes/OFFLINE-KIT/offline-kit/scripts/eject_offline.sh
```

This is the normal eject command. It automatically includes verified AI-helper cleanup and uses macOS system utilities without `make`, Git, Python, `xcrun`, or `xcode-select`. No Developer Tools installation is needed. On a Mac without Command Line Tools, invoking Apple's `make` can request their installation before any toolkit code runs; use the Bash command above instead.

On development Macs that already have Command Line Tools, the Makefile convenience target also works:

```sh
cd ~
make -f /Volumes/OFFLINE-KIT/offline-kit/Makefile eject
```

If macOS names a Zsh or Bash process whose working directory is on the SSD, run `cd ~` in the tab identified by eject. The shell can stay open. Eject retries when that shell releases its working directory.

If macOS names a login session, use `tty` to identify the blocking tab. If it is the tab running eject, open a fresh terminal at home with `open -a Terminal "$HOME"`, save work and close the original tab, then run eject in the new window. If another tab holds the SSD, eject waits up to 60 seconds for you to close it and retries automatically. A login process can retain its original directory after its shell changes directory.

The optional development-Mac home shortcut is tracked in [config/home.Makefile](config/home.Makefile). It makes `make eject` succeed harmlessly when the SSD is already unmounted. It still requires `make` and is not the M1 path without Command Line Tools. A command pointing at a file on the SSD cannot load that file after ejection.

The eject script derives and verifies the current volume, stages itself and its mount guard in temporary storage, gracefully stops the SSD UI and the private map trial server launched from the toolkit or its sibling `offline-kit-main` checkout, runs `bootstrap.sh stop` for toolkit-owned Ollama, releases verified blockers, then attempts normal ejection. If mount identity changes, process inspection fails, or the stop command fails, blocker cleanup and ejection do not run. Wait for “Safe to unplug.” Running from inside the SSD reports the Bash command to rerun from home, because a child process cannot change its parent shell’s directory.

All eject entry points include helper cleanup; `eject-release-ai-helpers` and `--release-ai-helpers` remain compatible. Helper cleanup resets temporary execution state in matching helpers, without quitting the host application. Same-user REPL helpers at recognized application paths require a verified Codex parent and **only a working-directory reference** to this SSD. Idle bare Bash/Zsh shells directly owned by ChatGPT or Codex can also be closed with a hangup signal, only if sleeping, without child processes or other SSD files open. This closes that integrated terminal session and loses its temporary shell state. Active shells, ordinary Terminal/iTerm shells, and file users are retained. The script never force-unmounts, force-kills, or terminates unrelated apps. If another application blocks ejection, or a helper stays alive or restarts, the drive stays mounted: close the named application/session and retry. Pass `--keep-ai-helpers` to the script to explicitly disable helper cleanup.


## License and release status

Original OFFLINE-KIT code is licensed under **AGPL-3.0-only**; see [LICENSE](LICENSE).
The repository and the v1.3.0 release remain private. This license choice
does not publish the repository or change its visibility. Third-party code,
fonts, tools, models and downloaded content retain their own terms; see
[third-party notices](THIRD_PARTY_NOTICES.md). No blanket license is granted
for user files or downloaded library content.

The [v1.3.0 release notes](docs/releases/v1.3.0.md) record the accepted M7
baseline, limits and rollback guidance. The [release baseline record](docs/PRIVATE_RELEASE_BASELINE.md)
records the refreshed verified backup. [M8 — Everyday use and content quality](docs/M8_PLAN.md)
is in progress. The [execution record](docs/M8_RESULTS.md) preserves 19/19
retrieval on the original set, but the [independent challenge set](docs/M8_QUALITY_INDEPENDENT_RESULTS.md)
still retrieves 0/8 answerable cases. Broader retrieval, synthesized-answer quality
and the seven-day M1 trial remain open. Runtime settings are unchanged.

## Mobile PWA planning

The [mobile planning package](docs/mobile/README.md) defines the proposed iPhone SSD companion, Safari/Chrome workflows, selective phone storage, external-app handoffs, optional Google Drive integration, and MOB-01 through MOB-10. Mobile source is reserved for `apps/pwa/`; desktop source remains in `frontend/`. Hardware feasibility and implementation are pending.

## Unified product acceptance

The [UP-00 product package](docs/product/README.md) defines the shared desktop/mobile parity matrix, frontend behavior, backend contracts and acceptance gates. [UPI-01](docs/product/UPI_01.md) adds versioned Python/browser contracts and an explicit catalog bridge with durable identities. Production frontend integration and paired device acceptance remain pending.

[UPI-02 foundations](docs/product/UPI_02.md) add shared presentation components
and desktop Appearance controls (theme, text size and motion). The separate
paired fixture review build is available with `npm run build:review` in
`frontend`; it is not the mobile production app. Mobile feasibility and paired
production acceptance remain pending.

### Desktop world-map prototype (MAP-01)

Home → Explore maps or Library → Maps opens the local worldwide overview after explicit [package preparation](docs/maps/MAP_01.md). It supports zoom 0–5; geographic search, directions and regional package management remain future work. The viewer has development-M5 evidence; target-M1 acceptance is pending. Existing M4 commands remain supported.

## Responsive frontend

The desktop frontend now provides collapsible phone/tablet navigation, visible
drive/catalog status with storage details, and compact Chat with collapsible
history and viewport-adaptive message space. Compact Library/Search details and
Download choose/review steps provide Back navigation that preserves list state. See the [responsive review and
validation record](docs/ui/RESPONSIVE_REVIEW.md). This is not a production mobile
PWA or a claim of physical iPhone/iPad keyboard or SSD compatibility.

Keep the launcher running and open the URL it prints in a browser on the same Mac. The default launcher opens the app directly.

## Questions and recommendations

Email us at [support@offlinekit.org](mailto:support@offlinekit.org).
