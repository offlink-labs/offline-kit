# Worldwide overview licensing review for Alpha.6 RC2

Prepared 2026-12-16 UTC. Decision support only; no legal clearance or publication authorization. Review scope is the bundled worldwide zoom 0–5 overview, not regional MAP-02 packages or additional models.

## Candidate and evidence

- Source: `d03ed7c60cd47863096f00699693f15fd6aa6f17`
- Local build from release commit `ac164b4`. The proposed version label does not imply a published tag.
- Archive: `offline-kit-alpha6-rc2.tar.gz`
- Archive SHA-256: `ef334e1256ce2b4f086509224205b02d848f53b3a07f6c715e5abadd7fff4f7e`; 28,544,900 bytes.
- Map: `maps/packages/global-overview/world.pmtiles`; 15,057,755 bytes; SHA-256 `3ee47d0c5a3daa80fae7d41994d88b4981e3458295425cc640b81771f053ec67`.
- Adjacent `NOTICE.md` matches `resources/maps/DATA_NOTICE.md`; SHA-256 `9454061175f4a384746bba93db46d77e887dd2b50b3426c3e460cbefb7670ffe`.
- Verification: 1,668 files including 559 tracked source matches, zero local-path findings. All 153 map tests passed. Packaged manual: four chapters, offline search, 113 local targets, zero external requests/browser failures.
- Original inventory, test logs and upstream observations remain in the internal review workspace. [Packaged notice inventory](component-notices.json) records paths, sizes and hashes from the exact archive; it is not a complete upstream bill of materials.

## Corrections completed

The version is now separate from the executable command: go-pmtiles 1.31.2; `pmtiles extract https://build.protomaps.com/20261206.pmtiles world.pmtiles --maxzoom=5`. The recipe agrees with the runtime command. Map bytes are unchanged. The packaged notice gives an extraction command and digest for the complete delivered machine-readable file, preserves attribution and ODbL links, and distinguishes it from the full upstream planet archive.

## Upstream input inventory for the reviewed archive

**Hold for review.** The generator is identified. The daily build manifest remains unavailable. RC2 includes the WorldCover credit. The remaining upstream questions and written decision are open.

### Direct observations

The [archive scan](overview-observations.json) records the recomputed archive, map and adjacent notice SHA-256 values above. All 42 [inventory rows](component-notices.json) and all 1,031 assets in the packaged [viewer manifest](../../../../../config/map-viewer.json) matched their sizes and SHA-256 values. The gazetteer database also matched its pinned digest. These checks validate the delivered bytes. Source ZIPs and the upstream planet were not downloaded.

The PMTiles v3 metadata identifies **Protomaps Basemap 4.15.2**, Planetiler 0.10.2 and OSM hourly sequence 124749 at 2026-12-06T04:00:00Z. The [Planetiler v0.10.2 tag](https://api.github.com/repos/onthegomap/planetiler/git/ref/tags/v0.10.2) resolves to `0e5588c4a6e8c29a270a33afe8df62027d889604`. The [metadata writer](https://github.com/onthegomap/planetiler/blob/0e5588c4a6e8c29a270a33afe8df62027d889604/planetiler-core/src/main/java/com/onthegomap/planetiler/archive/TileArchiveMetadata.java#L120-L132) takes this hash from [Planetiler build information](https://github.com/onthegomap/planetiler/blob/0e5588c4a6e8c29a270a33afe8df62027d889604/planetiler-core/src/main/java/com/onthegomap/planetiler/util/BuildInfo.java#L18-L29). The March build timestamp applies to that tool. The basemap profile commit and December build invocation are separate unknowns.

To reproduce the layer counts, decode the gzip PMTiles root directory, expand its 1,047 run entries across all 1,365 tile IDs, and decompress the vector tiles. Count each layer once per addressed tile when it contains a feature. Read the landcover feature tags through each layer's key and value tables. Eight layers had features. Buildings appeared only in the metadata schema. Landcover appeared in 1, 4, 16, 61, 204 and 645 tiles at zooms 0 through 5 respectively.

### Build inputs and limits of the evidence

The [reference profile](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/Basemap.java#L261-L336) at `42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123` matches the reported versions. Its [data licensing notes](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/LICENSE_DATA.md) and processing rules support the following inventory. Only a build record or equivalent evidence can establish the exact profile revision, options and input hashes used on December 6.

| Input | Evidence and remaining question |
| --- | --- |
| OpenStreetMap PBF | The embedded attribution, description and replication sequence identify OSM. ODbL 1.0. Confirm the exact PBF or replication chain and digest. |
| Natural Earth vector GeoPackage | Named in metadata. Public domain. Reference [earth](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Earth.java#L29-L49) and [water](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Water.java#L290-L327) rules use 50m through z4 and 10m at z5. Antarctic glaciation also uses Natural Earth. Confirm the GeoPackage edition and digest. Gazetteer versions below apply separately. |
| OSM coastline polygons | Reference land and water split 3857 archives from osmdata.openstreetmap.de are ODbL inputs. Direct polygon features start at z6 in those rules, outside this extract. No claim about their use elsewhere in the full build. |
| Daylight landcover and ESA WorldCover | [Landcover rules](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Landcover.java#L22-L55) map Daylight classes at z0–7. The observed non-glacier classes support a source beyond Antarctic ice. Evidence below supports WorldCover 2020 v100 via Daylight. Confirm the historical build inputs. |
| Place and boundary enrichment | [Places](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Places.java#L165) uses Tilezen and Natural Earth derived [places.csv](https://github.com/protomaps/basemaps/pull/452). [CountryCoder](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/feature/CountryCoder.java#L25) reads borders.json. Reference blobs and remaining terms questions appear below. |
| Ranking and language processing | The reference uses qrank.csv.gz for POIs and pgf-encoding.zip for text. POIs occur in 38 z5 tiles. The archive identifies NotoSansDevanagari-Regular encoding v1. Confirm the production QRank snapshot, PGF archive and flags. Glyph matches below cannot identify the encoding ZIP. |

### December 6 build search

The indexed [build listing](https://maps.protomaps.com/builds/) associated `20261206.pmtiles` with 4.15.2. The [official OSM state record](https://planet.osm.org/replication/hour/000/124/749.state.txt) independently returned sequence 124749 and 2026-12-06T04:00:00Z, matching the delivered file. Neither identifies the exact planet PBF.

No daily input manifest was recovered. On December 16 UTC the [live index](https://build-metadata.protomaps.dev/builds.json) listed December 10–15 among 61 entries. Its fields describe outputs (key, size, upload time, version). The [PMTiles object](https://build.protomaps.com/20261206.pmtiles) and [layer stats](https://build.protomaps.com/20261206.layerstats.parquet) returned 404. The [mirror](https://source.coop/protomaps/openstreetmap) and [nearest archived index examined](https://archive.org/wayback/available?url=build-metadata.protomaps.dev%2Fbuilds.json&timestamp=20261208) predated this build. The [public workflow query](https://api.github.com/repos/protomaps/basemaps/actions/runs?created=2026-12-05..2026-12-07&per_page=100) returned zero runs for December 5–7. Those results cannot rule out private build records.

### WorldCover attribution in RC2

[Protomaps](https://docs.protomaps.com/basemaps/layers#landcover) specifies Daylight at z0–7. [Daylight](https://daylightmap.org/2023/10/11/landcover.html) identifies the 10 m 2020 raster. [ESA](https://esa-worldcover.org/en/data-access) identifies this edition as [WorldCover 2020 v100](https://doi.org/10.5281/zenodo.5571936). This supports using 2020 in the credit.

The [reference implementation](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Landcover.java#L16-L95) assigns IDs 1–7 to barren, glacier, farmland, scrub, grassland, forest and urban_area respectively. The archive contains all seven pairs plus glacier ID 1, consistent with Antarctic supplementation. The alternative Overture handler lacks this ID assignment. See [feature counts](overview-observations.json) under `landcover_feature_ids_per_directory_entry`. Decode MVT Feature field 1 and the kind tag once per feature per directory entry before expanding tile runs. Missing IDs are counted separately. This strongly supports the Daylight path. The specific GeoPackage hash and production flags remain unverified.

**Credit and adaptation summary implemented in RC2** based on [ESA's instructions](https://esa-worldcover.org/en/data-access) and [Protomaps licensing notes](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/LICENSE_DATA.md)

> © ESA WorldCover project 2020 / Contains modified Copernicus Sentinel data (2020) processed by ESA WorldCover consortium.
>
> [WorldCover 2020 v100](https://doi.org/10.5281/zenodo.5571936) is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Daylight Map Distribution vectorized the data. Protomaps remapped classes, simplified polygons and generated vector tiles. Offline Kit extracted zooms 0–5.

The packaged adjacent notice matches [DATA_NOTICE.md](../../../../../resources/maps/DATA_NOTICE.md) byte for byte. The handbook also includes the same file under `manual/references/resources/maps/DATA_NOTICE.md` so its relative notice links work offline. The [kit notices](../../../../../THIRD_PARTY_NOTICES.md), their handbook copy and the [viewer metadata](../../../../../config/map-viewer.json) also identify ESA WorldCover and CC BY 4.0. Both map views use [the shared credit](../../../../../frontend/src/MapAttribution.tsx). The visible credit identifies worldwide landcover. Expand the adaptation details for the dataset link and processing history. Regional data credits remain separate.

### Dataset evidence for the matching profile

- **Borders.** [Profile borders.json](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/resources/borders.json) and [CountryCoder at 91f7c74](https://github.com/rapideditor/country-coder/blob/91f7c7434b3ab8e4abc828d8869cad1013fdc840/src/data/borders.json) share Git blob `9af0d6fa70afdfbe25373cfc2ffca90850ab088d`. The [ISC notice](https://github.com/rapideditor/country-coder/blob/91f7c7434b3ab8e4abc828d8869cad1013fdc840/LICENSE.md) covers the repository software. Review any separately sourced data terms and notice obligations for the use of this lookup.
- **Label thresholds.** [places.csv](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/resources/places.csv) has Git blob `2e9b7303340e394cd90e702253b12a2d4ff192ad`. [PR 452](https://github.com/protomaps/basemaps/pull/452) describes the country configuration and Natural Earth extraction. [PR 522](https://github.com/protomaps/basemaps/pull/522) adds a British Columbia exception. The profile credits Tilezen for countries and Natural Earth for regions and localities. Recover the original Tilezen revision and terms and the Natural Earth database edition.
- **Ranking and text.** [QRank data](https://qrank.toolforge.org/) is CC0 1.0. The [PGF project](https://github.com/wipfli/pgf-encoding/blob/d89d7154ef4c0d7c5d1628d69ae0abab01beede0/README.md#license) distinguishes CC0 encoding tables, OFL fonts and MIT code. The [v1 table](https://github.com/wipfli/pgf-encoding/blob/d89d7154ef4c0d7c5d1628d69ae0abab01beede0/encoding/NotoSansDevanagari-Regular-v1.csv) matches the metadata name and version. The production ZIP and QRank CSV digests remain open. The profile can reuse cached files, so current downloads cannot establish historical inputs.

### Glyph and sprite evidence

All 768 base glyph files across Regular, Medium and Italic match the [original asset commit](https://github.com/protomaps/basemaps-assets/commit/783bec243c2c206dc9ba4bac5afe564ca03c140d) by Git blob ID after directory renaming. The maintainer confirms [OFL source fonts](https://github.com/protomaps/basemaps-assets/issues/2#issuecomment-1884879867) and [separate asset licensing](https://github.com/protomaps/basemaps-assets/issues/2#issuecomment-1890303203). The [font script](https://github.com/protomaps/basemaps-assets/commit/7cbc49210294f26e4fd9a130276337c775850fcd) postdates the base files. Exact TTF releases and tool versions remain open.

The [reference sprite generator](https://github.com/protomaps/basemaps/tree/c4cac3d4b3b0c0b657bf61ebaa89659e83f4a362/sprites) uses spritegen 0.1.0 with spreet 0.8.0. Matching refill.svg groups against flavors/light.json after the townspot-s-rev and capital-s renames yields all 53 names in both shipped JSON scales. The extra configured nature_reserve has no corresponding group. This verifies the symbol inventory only. Compare raster outputs and establish the artwork sources and permissions for [capital](https://github.com/protomaps/basemaps/pull/488), [arrows](https://github.com/protomaps/basemaps/pull/501), [shields](https://github.com/protomaps/basemaps/pull/518) and [additional POI outputs](https://github.com/protomaps/basemaps-assets/commit/6982ef3f9749e97eaa81bf478a1d0cf3e222fa3f) before extending the default Mapzen MIT attribution to additions.

### Other packaged inputs

- **Gazetteer.** [Source URLs, ZIP hashes and SQLite digest](../../../../../config/map-gazetteer.json) cover Natural Earth 10m populated places simple 5.1.2 and admin 0 countries 5.1.1, public domain. The manifest reports 7,600 records.
- **Glyphs.** [Asset revision](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/README.md) supplies 256 ranges each for Noto Sans Regular, Medium, Italic and Devanagari Regular v1 under the bundled OFL 1.1 notice. The [alias script](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/scripts/symlink_and_download_devanagari.sh) overrides four ranges spanning 62720–63743. Those four blobs match [PGF glyph ranges at 96cbacf](https://github.com/wipfli/pgf-glyph-ranges/tree/96cbacf2e76adaf0f111d8d082379ee018d0010a/font/NotoSansDevanagari-Regular-v1). This identifies equivalent content. The historical checkout, constituent Noto releases and [font tool](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/scripts/create_fonts.sh) version remain unknown.
- **Sprites.** The v4 light JSON and PNG pairs at 1x and 2x include Mapzen MIT attribution. Check the source artwork and terms for [additional POI icons](https://github.com/protomaps/basemaps-assets/commit/6982ef3f9749e97eaa81bf478a1d0cf3e222fa3f) and [arrows](https://github.com/protomaps/basemaps-assets/commit/b0b8302925351b0442f352a962e70b411cc76d63), including the v4 generation recipe.
- **Software.** [Frontend dependencies](../../../../../frontend/package.json) identify @protomaps/basemaps 5.7.2, pmtiles 4.5.0 and maplibre-gl 6.18.0. See [renderer notices](../../../../../frontend/public/assets/licenses) and the packaged notice inventory. Renderer versions are independent of the tile edition and extraction CLI.

### Evidence needed for disposition

Request the December 6 build manifest or equivalent publisher confirmation for Protomaps 4.15.2, OSM sequence 124749. Include the profile commit, flags, source releases and hashes, enrichment resources and attribution instructions. Record any unavailable items and the reviewer's disposition. If notice corrections change shipped bytes, regenerate the archive and evidence, reassess affected checks and obtain a decision for the new hashes. Preserve these observations under the original digest. The classification, access offer, recipient terms and commercial scope below still require a written decision.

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

## Verification and scope

The [member comparison](archive-delta.json) covers the reviewed RC1 archive and this RC2 build. Map data, glyphs, sprites and gazetteer bytes are unchanged. The adjacent notice has a new digest. Other differences include UI source and generated assets, configuration, release notes, packaging script and regenerated handbook files.

The restricted offline frontend build passed using the existing qualified npm archive and cache. The setup packager verified the extracted handbook. The [Chromium run](browser-check.json) used the packaged production UI and PMTiles with synthetic catalog responses at 1440×960, 390×844 and 320×740. The ESA credit, source and license links and expanded details fit without clipping. The run recorded no outbound requests or page errors. It checked link destinations without visiting external sites.

The [initial acceptance record](../acceptance-pending.json) remains rejected with no approval. The collector verified the sidecar and archive against the local build commit. Hosted CI, hardware qualification, privacy review and the licensing decision must be assessed for this candidate. Prior approvals or test outcomes have not been transferred.

## Non-hardware review follow-up — 2026-12-16 UTC

Licensing remains **HOLD**. [Terms analysis](gate-review-20261216/LICENSING_TERMS.md) adds an explicit WorldCover CC BY 4.0 / ODbL component-interaction decision, without assuming a downstream ban or automatic waiver requirement. [Asset provenance](gate-review-20261216/ASSET_PROVENANCE.md) corrects the POI-artwork citation: basemaps PR 519 concerns ranking; asset commit 6982ef3 identifies generated POI additions. The pinned assets README declares directory-specific OFL/MIT terms; it is stronger publisher-terms evidence than the older tentative issue discussion, but does not settle the complete artwork rights chain. The font recipe followed base glyph generation by 58 minutes 6 seconds; its historical source/tool revisions remain unpinned.

The [delivery inspection](gate-review-20261216/delivery-notice-review.json) confirms the complete bundled map is a plain PMTiles v3 archive member extractable without app authentication, with separate component terms preserved. No separate Terms/EULA filename was found. This does not establish the legally required access object or assess off-archive purchase/hosting terms. A [decision-response form](gate-review-20261216/DECISION_RESPONSE.md) and [unsent bounded publisher request](gate-review-20261216/PUBLISHER_REQUEST_DRAFT.md) make the remaining questions concrete.

The [exact-candidate technical privacy review](gate-review-20261216/PRIVACY_REVIEW.md) passed within its stated scope; [recorded CI](gate-review-20261216/ci-evidence.json) is complete for source-corresponding merged commit 93949f3. These technical results do not clear licensing. All RC2 hardware/manual qualification remains separate; no RC1 result is transferred. The initial collector record above remains preserved as historical evidence.
