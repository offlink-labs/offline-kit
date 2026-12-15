# Privacy and license review · December 15, 2026

## Scope and coordination

Initial reviewed artifact: combined PR #22 archive, SHA-256
`e7ef26608dad207888a5f54fa579d86d9a845cc005a1ade158f6a4adf7d8c781`,
1,663 members, source `d42aa04`. PRs #22 and #23 are merged. Corrections are
isolated on `feat/release-privacy-licenses`, based on merged release `929dc82`.
[PR #24](https://github.com/offlink-labs/offline-kit/pull/24) owns hosted
authorization changes; this review leaves its workflow, policy documentation and
tests untouched. Historical hardware records are not modified.

Two separate agent reviews examined privacy and actual bundled licenses/source.
These are scoped technical reviews, not independent human approval or blanket
legal clearance. Rebuilt bytes require a fresh inventory and acceptance record.

## Integration status

The corrections and bounded storage-verb retrieval fix are integrated on an
isolated branch based on shared release `7390882`, including PR #26's indexing
fix and PR #24/#25 release authorization work. PR #27's evidence branch remains
unchanged. [Corrected-candidate USB evidence](../evidence/releases/v0.1.0-alpha.6-rc.1/privacy-storage-fix/RESULTS.md)
is preserved under its original source and archive hashes. The combined artifact
requires its own inventory, technical review, CI and acceptance record.

## Privacy findings and corrections

The original archive contained no runtime state, logs, project data, `.git`, or
`.env` payload. Pattern inspection found no home-directory paths, private-key
headers or GitHub tokens. The sole SQLite payload was the pinned public
gazetteer. No exposed private data was identified within this review's scope.

Diagnostics use strict event and health allowlists, bounded private local files,
pinned paths, retention, atomic replacement and no upload transport. Previews do
not persist in browser storage; export and clearing reject changed workspaces.
These observations do not establish forensic erasure or protection from every
process on an unlocked host.

The privacy document incorrectly named managed Ollama port 11434, implied every
browser launch required a password, and described the repository as private.
Corrections distinguish the kit's 11435 service, optional password configurations,
packaged bearer sessions and public-source release review. The old archive's
privacy gate should remain on hold until the corrected artifact is reviewed.

## License findings and corrections

The archive distributes `world.pmtiles`. Its notice named ODbL without a direct
license link, and the map displayed attribution only inside a closed disclosure.
OSM asks distributors of data to name and directly link the license; OSMF's
interactive-map guidance calls for attribution without initial interaction.
See [OSM copyright](https://www.openstreetmap.org/copyright) and
[OSMF attribution guidance](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines).

The correction adds a direct ODbL 1.0 notice with the pinned data source and
extraction recipe, packages it beside the overview, and displays attribution
beside the map without opening controls. Selected regional attribution remains
visible. Top-level notices now distinguish bundled data, renderer, reader,
manual and font materials from later optional downloads. Original upstream
license texts and map data bytes remain unchanged.

Already present: application AGPL text and source/build recipes; React runtime
licenses; MapLibre/transitive map notices, PMTiles, Protomaps and sprite notices;
Foliate source/provenance/local-patch record and MIT/BSD texts; Poppins, Lexend,
JetBrains Mono and Noto OFL notices; manual source and Astro/Starlight notices;
Natural Earth source hashes and build scripts. Natural Earth confirms its data
is [public domain](https://www.naturalearthdata.com/about/terms-of-use/).
Model weights and optional translation binaries are outside this archive.

## License gate remains open

Notice corrections alone do not complete the documented map redistribution
decision. [Maps licensing](../maps/LICENSING.md) records preliminary guidance and
requires final written, hash-specific clearance for applicable map distributions.
The reviewer must establish how the bundled overview is classified under ODbL,
whether the archive plus documented extraction/source offer meets any applicable
access/share-alike obligations, and recipient redistribution rights. Do not infer
clearance for this overview from older regional trials or upstream software
licenses. Record the exact archive and data hashes with the decision.

No publication, production catalog population, license-policy waiver or release
approval is authorized by this review. Physical requirements are listed in
[the current testing checklist](PHYSICAL_RELEASE_TESTS.md).
