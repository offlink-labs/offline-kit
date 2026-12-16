# Worldwide overview: exact-candidate licensing decision

Prepared 2026-12-15. Decision support only; no legal clearance or publication authorization. Review scope is the bundled worldwide zoom 0–5 overview, not regional MAP-02 packages or additional models.

## Candidate and evidence

- Source: `9c7029b5814336cd9779b5cadaf735401441e656`
- Merged PR: https://github.com/offlink-labs/offline-kit/pull/28
- Archive: `offline-kit-alpha6-rc1-reviewed.tar.gz`
- Archive SHA-256: `75ed4a3a49f9ea1187b9d616140c6a91fe875f75bdef8c9dd3b812923033a958`; 28541734 bytes.
- Map: `maps/packages/global-overview/world.pmtiles`; 15,057,755 bytes; SHA-256 `3ee47d0c5a3daa80fae7d41994d88b4981e3458295425cc640b81771f053ec67`.
- Adjacent `NOTICE.md` matches `resources/maps/DATA_NOTICE.md`; SHA-256 `cdaf402de3ebcbbb9024e1c44a8ab8522452fcae4ab51ccdb6942658b6e19a8e`.
- Verification: 1,665 files, zero local-path findings; 152 map tests passed. Packaged manual: four chapters, offline search, 113 local targets, zero external requests/browser failures.
- Original inventory, test logs and upstream observations remain in the internal review workspace. [Packaged notice inventory](component-notices.json) records paths, sizes and hashes from the exact archive; it is not a complete upstream bill of materials.

## Corrections completed

The version is now separate from the executable command: go-pmtiles 1.31.2; `pmtiles extract https://build.protomaps.com/20261206.pmtiles world.pmtiles --maxzoom=5`. The recipe agrees with the runtime command. Map bytes are unchanged. The packaged notice gives an extraction command and digest for the complete delivered machine-readable file, preserves attribution and ODbL links, and distinguishes it from the full upstream planet archive.

## Remaining factual and legal questions

A bounded GET of source bytes 0–126 returned HTTP 404 on 2026-12-15. No full upstream download was attempted. The date URL is provenance, not proven durable access. Embedded metadata records OSM replication time 2026-12-06T04:00:00Z, Planetiler 0.10.2 and generator commit 0e5588c4a6e8c29a270a33afe8df62027d889604. This does not establish a complete inventory of upstream generation inputs or their exact editions. Natural Earth and other upstream input editions and full transformation provenance still need reviewer disposition or additional evidence.

Protomaps calls its basemap a Produced Work; OSMF guidance considers intended extraction when distinguishing databases from other outputs. Neither statement alone settles this downstream delivery. [Protomaps downloads](https://docs.protomaps.com/basemaps/downloads), [OSMF guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline).

ODbL sections 4.2–4.8 address notices, attribution, share-alike, data access and recipient restrictions. The reviewer must identify the applicable duties and the exact object or method to offer. [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

## Concrete proposal for review — not published

The candidate contains the complete z0–5 file and notice; recipients would receive them with the kit. If approved, provide a free, durable, account-independent copy of that exact map with notice and checksum manifest through the approved map hosting service. Do not rely on the daily upstream URL. Preserve recipient copying/redistribution rights independently of application terms. If the legally required object is an upstream derivative database or its complete alteration method, obtain and preserve that exact material before distribution; the zoom extraction command alone does not describe the full upstream generation process.

## Written decision requested

1. Classify this exact map and state the rationale and whether prior regional guidance applies.
2. Approve the complete bundled file plus proposed durable offer, or identify the precise additional database, inputs or transformation method required.
3. Approve the source/component notice inventory, including Natural Earth, glyphs, sprites and software, or enumerate missing evidence/corrections.
4. Confirm recipient terms and any app purchase/authentication relationship preserve required map rights.
5. Specify worldwide/commercial distribution scope, availability commitments and conditions.
6. State whether the candidate is cleared, cleared subject to named conditions, or held. Bind the decision to the archive/map/notice hashes above.

Reviewer role: PENDING
Decision date: PENDING
Decision and rationale: PENDING
Conditions and evidence resolving each: PENDING
Durable decision reference: PENDING

The repository's `docs/maps/LICENSING.md` states: “Do not publish the candidates or populate the production catalog before written hash-specific approval.” That existing hold remains. The user has also expressly withheld publication authorization. This packet does not contact counsel or substitute for qualified review.

## Browser candidate delta

The prior licensing candidate remains preserved. This candidate changes only CLI browser startup, Getting Started, and its generated manual page/search index. Map data and notice hashes are unchanged. This packet carries the new archive digest for review; it does not imply approval or transfer physical evidence from the prior artifact.
