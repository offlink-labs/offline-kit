# Maintain Offline Kit from Terminal

Run commands from the folder containing `bootstrap.sh`. Use the kit’s provisioned Python and reviewed tools. Keep test work in disposable directories and preserve the working drive.

## First run

[Get started](GETTING_STARTED.md) covers installation and the first offline check. [Check the runtime](docs/OFFLINE_REBUILD.md) before rebuilding on another Mac. A source checkout lacks models and compiled assets.

## Typical maintenance

| Command | Effect |
| --- | --- |
| `make doctor` | Report local readiness |
| `make index` | Incrementally index local files |
| `make index-stats` | Inspect the catalog |
| `make index-verify` | Verify catalog integrity |
| `make sync-local` | Refresh the local index |
| `make sync` | Update registered repositories when reachable and index |
| `make content-status PROFILE=starter` | Inspect installed pack state |

Check the [catalog procedure](docs/knowledge/content-catalog-v3.md) before rebuilding receipt-backed data. Keep private content out of reports.

## Plan and install content

Review sources, terms and capacity while planning. Installation and updates may use the network.

```sh
make content-list
make content-plan PROFILE=starter
make content-install PROFILE=starter MAX_GB=2
make content-verify PROFILE=starter
make index
```

Use `PACK_OVERRIDE=programming` for a single pack. An explicit update uses `make content-update PROFILE=starter`; it retains historical receipts and verified objects. Review free space before each run. [Saved plans and recovery](docs/knowledge/content-catalog-v3.md#install-a-saved-plan) explain retries.

## Local translation and cited answers

Prepare translation packages and dependencies separately while online. Check available pairs before translating.

```sh
make translation-status
make translate FROM=en TO=es Q='Local documentation only'
```

A glossary can be supplied with `GLOSSARY=path/to/glossary.json`. Preserve its source/target language and ordered phrase rules. Use the glossary procedure below for the candidate Bergamot runtime. Test ambiguous phrases in both directions with a qualified reader.

For cited questions, use `make ask Q='What does the indexed passage say?'`. Ordinary `make chat` skips retrieval. [Chat and semantic search](docs/ai/local-chat.md) cover model readiness and optional embeddings.

### Prepare translation and a glossary

For Argos, stage reviewed `.argosmodel` files under `models/argos/` and install
these into the SSD-local Argos environment. The Bergamot candidate needs its
reviewed Node runtime, package and English↔Spanish models staged locally.
`make translation-prepare-runtime` verifies and extracts the staged package and
applies the pinned worker shim; it does not download assets. For an explicitly
reviewed local evaluation, set `translation.runtime` to `bergamot` in
`config/ai.json`. Keep the configured default until the target-device and
both-direction acceptance checks pass. See the [migration specification](docs/M5_BERGAMOT_MIGRATION_SPEC.md).

Bergamot alone supports pair-specific glossaries. Save a JSON file below the
ignored `models/translation/glossaries/` directory:

```json
{"schema_version":1,"pairs":{"es-en":[{"source":"banco que está frente al parque","target":"bank across from the park"}]}}
```

```sh
make translate FROM=es TO=en GLOSSARY=models/translation/glossaries/travel.json Q='Por favor, deja el paquete junto al banco que está frente al parque.'
```

Entries match whole words or phrases, longest first. Keep ambiguous terms
phrase-specific: a global `banco` → `bank` rule can mistranslate a park bench.
Protected markers must survive translation or the operation fails. The CLI
reports matched entries. Limits are 1 MB per file, 50 entries per direction and
256 UTF-8 bytes per source/target phrase. A glossary supplies explicit wording;
it does not infer the intended meaning.

### Evaluate retrieval and graph candidates

Use [local Chat](docs/ai/local-chat.md) for semantic model provisioning and
commands. Run `make ai-evaluate` only against its documented synthetic fixture
or a reviewed equivalent; an arbitrary personal catalog cannot establish model
quality. For an optional Graphify trial, record `scope`, document count, FTS
recall, graph recall and peak memory in JSON, then run
`make graph-benchmark REPORT=/path/to/report.json`. Adoption requires a selective
trial within configured document/memory limits and the configured recall gain.
It does not authorize broad indexing.

## Kiwix and legacy library commands

```sh
make library-list
make library-plan PACK=programming
make library-download PACK=programming
make kiwix-status
make kiwix-open
```

Download only after reviewing the plan. ZIM downloads require explicit enablement. Review `make content-plan PACK_OVERRIDE=wikipedia` before using `make content-install PACK_OVERRIDE=wikipedia KIWIX_ENABLE=1`. The catalog indexes ZIM metadata; Kiwix searches the archive itself. Verify the edition and free space before transfer.

To copy existing ZIM files, choose **Library → Add Kiwix archives**, select the
files and wait for copying and the single automatic reindex. Existing filenames
are refused; the reported SHA-256 is a local integrity hash. Article search stays
inside Kiwix. **Delete from SSD** requires confirmation and protects registered
pack files, projects, repositories, code and configuration.

For a separate expanded Python documentation copy, review the trusted archive
before extracting. ZIP text is already searchable without extraction.

```sh
mkdir -p knowledge/programming/python-3.12
unzip -n knowledge/programming/python-3.12-docs-html.zip -d knowledge/programming/python-3.12
make index
```

## Offline maps and travel records

These commands use the installed legacy geographic datasets. They are separate from the visual PMTiles viewer.

```sh
make maps-regions
make maps-query REGION=us-new-york-city Q=Manhattan
make maps-bbox REGION=uk-london WEST=-0.2 SOUTH=51.4 EAST=-0.1 NORTH=51.6
make travel-query COUNTRY=ES CITY=Valencia
make travel-status
```

`make maps-convert REGION=us-new-york-city` builds derived data from a staged source. Confirm the registered source first. [Regional catalog operations](docs/maps/operations.md) cover current map downloads and refreshes. Check dates on travel records before relying on them.

For the reviewed Lisbon prototype, the Maps search panel accepts
`maps/imports/places-index/pt-lisbon/m4-2026-11-11/places.sqlite` and the separate
address package at `maps/imports/places-index/pt-lisbon-addresses/m4-2026-11-11-v2/places.sqlite`.
Review the displayed hash, space and attribution before installing. The named-point
v2 update is at `maps/imports/places-index/pt-lisbon/m4-2026-11-11-v2/places.sqlite`;
updating retains the prior verified edition for explicit rollback. Removal keeps
the import source. These are selected points, not complete address coverage.
The [MAP-05 record](docs/maps/MAP_05.md) preserves provenance and open gates.

## Personal Git projects

Inspect the registry with `make repos-status`. Network operations include `make repos-update`, `make projects-pull` and `make project-push NAME=myproject`. Review changes and the publishing account before using them.

For a registered project, stage a named file with `make project-stage NAME=myproject FILE=README.md`, then commit with `make project-commit NAME=myproject MSG='Describe the change'`. Use a neutral agent identity when acting for this workspace. Register a personal project only after reviewing its remote and license. Replace
the URL with the approved remote; registration and pull are separate actions.

```sh
make repo-add NAME=myproject KIND=personal URL=https://github.com/arelis-offlink/example.git BRANCH=main
make projects-pull
```

The URL is a placeholder, not a repository to create or publish. Check the
approved authenticated account before GitHub operations. Never execute a newly
downloaded project's code merely because it was copied.

For a merge, first enter the project, confirm its working tree is clean and switch
to the target branch. Return to the kit root and run
`make project-merge NAME=myproject FROM=feature-x INTO=main`. Resolve conflicts
inside the project or use `git merge --abort` there. The helper does not push,
rebase, reset or force-push automatically.

## Portable SSD-owned runtime

Models, projects, content, derived indexes and runtime state live under the workspace. Applications run on the Mac. Keep the actual checkout path in commands, including paths with spaces.

### Preparing the runtime while online

Follow [runtime inventory and rebuild](docs/OFFLINE_REBUILD.md). Pin dependencies and record their provenance before disconnecting.

### Recovery on a compatible new Mac

Use [relocation checks](docs/OFFLINE_REBUILD.md#alternate-paths-and-accounts) and [backup recovery](docs/RECOVERY.md). A successful inventory does not establish a clean-Mac qualification.

### Stop services and eject the SSD

[Stop and eject safely](GETTING_STARTED.md#safe-shutdown-and-removal). Wait for the reported safe-removal result before unplugging.

## Safety and offline scope

Use synthetic data for destructive or interrupted-operation tests. Downloaded files and repository contents remain untrusted input. Indexing can retain excerpts. Review [privacy](docs/privacy.md), source terms and [specialist tests](docs/testing.md).

## License and release status

Check the [release acceptance procedure](docs/RELEASE_ACCEPTANCE.md) for the selected archive. Consult [notices](THIRD_PARTY_NOTICES.md) for bundled components. Earlier acceptance applies only to its recorded scope.

## Questions and recommendations

Include a reproducible synthetic example and the exact command in a [support report](docs/troubleshooting.md#make-a-good-bug-report).

<a id="mobile-pwa-planning"></a>

<a id="unified-product-acceptance"></a>

<a id="desktop-world-map-prototype-map-01"></a>

<a id="responsive-frontend"></a>

## Busy eject sessions and helper cleanup

Use the [normal shutdown procedure](GETTING_STARTED.md#safe-shutdown-and-removal)
first. If eject names a shell, run `cd ~` in that tab. For a login-session blocker,
use `tty` to identify the tab, save its work and close it; retry from a fresh
Terminal window at home. Eject can wait up to 60 seconds for another tab to close.

Helper cleanup is included by default. It releases only verified directory-only
helpers and qualifying idle integrated shells; closing such a shell loses its
temporary state. Active shells and unrelated applications remain running. Pass
`--keep-ai-helpers` to `scripts/eject_offline.sh` to disable helper cleanup. A
remaining blocker, changed mount, failed process inspection or failed service stop
leaves the drive mounted. Close the named session and retry; never force eject.
The optional [home Makefile](config/home.Makefile) requires developer tools and
supports `FILE=` for another mount path. The Bash eject path needs no developer tools.

[Content parser and storage contracts](docs/CONTENT.reference.md) describe processing
limits. [Historical technical observations](TECHNICAL_GUIDE.reference.md) preserve
prior acceptance and product scope.
