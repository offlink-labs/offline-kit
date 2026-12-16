# Worldwide overview licensing review for Alpha.6 RC2

Prepared 2026-12-16 UTC. Decision support only; no legal clearance or publication authorization. Review scope is the bundled worldwide zoom 0–5 overview, not regional MAP-02 packages or additional models.

## Prospective reviewer outreach

[Shortlist and qualification sources](REVIEWER_SHORTLIST.md) · [Unsent email draft](OUTREACH_EMAIL.md). These are research and drafting materials. Qualified approval remains pending.

## Decision needed

**Pending written clearance.** Start with the [reviewer handoff and cover note](REVIEWER_HANDOFF.md). Read the [proposed decision](PROPOSED_DECISION.md), then complete the [decision form](WRITTEN_DECISION.md). It identifies the proposed access offer, unresolved rights questions and exact artifacts. The evidence covers the worldwide overview only.

| Topic | Evidence for review | Residual uncertainty |
| --- | --- | --- |
| [December build](BUILD_EVIDENCE.md) | Matching 4.15.2 source tree, OSM state, Natural Earth 5.1.2 endpoint, measured Daylight and PGF files | Production flags, cache and full PBF digest |
| [Dataset reconstruction](DATASETS.md) | All 7,542 reference label rows accounted for. All 57 extracted POI occurrences are national parks outside the QRank grading list. | Confirm whether Tilezen or CountryCoder terms require additional notices. |
| [Fonts](FONTS.md) | 1,024 glyphs and four UI fonts matched. Notices checked. | Determine sufficiency of the composite Noto copyright and reserved-name evidence. |
| [Sprites](SPRITES.md) | Four atlas files matched. All 53 names traced. Both commits that changed the six shapes contain the same LICENSE.md text packaged in RC2. | Determine grant coverage for one arrow and five Dutch road shields. |

## Candidate and evidence

- Source: `d03ed7c60cd47863096f00699693f15fd6aa6f17`
- Built on `ac164b4` and verified against [merged release 93949f3](https://github.com/offlink-labs/offline-kit/commit/93949f3fee0f73f6799a5042b58bdae884432e20). No published RC2 tag is assumed.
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

The [archive scan](overview-observations.json) records the recomputed archive, map and adjacent notice SHA-256 values above. All 42 [inventory rows](component-notices.json) and all 1,031 assets in the packaged [viewer manifest](../../../../../config/map-viewer.json) matched their sizes and SHA-256 values. The gazetteer database also matched its pinned digest. These checks validate the delivered bytes. The separate [build review](BUILD_EVIDENCE.md) downloaded the PGF ZIP and Daylight file, inspected only the final 65,536 bytes of the Natural Earth ZIP and did not download the upstream planet.

The PMTiles v3 metadata identifies **Protomaps Basemap 4.15.2**, Planetiler 0.10.2 and OSM hourly sequence 124749 at 2026-12-06T04:00:00Z. The [Planetiler v0.10.2 tag](https://api.github.com/repos/onthegomap/planetiler/git/ref/tags/v0.10.2) resolves to `0e5588c4a6e8c29a270a33afe8df62027d889604`. The [metadata writer](https://github.com/onthegomap/planetiler/blob/0e5588c4a6e8c29a270a33afe8df62027d889604/planetiler-core/src/main/java/com/onthegomap/planetiler/archive/TileArchiveMetadata.java#L120-L132) takes this hash from [Planetiler build information](https://github.com/onthegomap/planetiler/blob/0e5588c4a6e8c29a270a33afe8df62027d889604/planetiler-core/src/main/java/com/onthegomap/planetiler/util/BuildInfo.java#L18-L29). The March build timestamp applies to that tool. The basemap profile commit and December build invocation are separate unknowns.

To reproduce the layer counts, decode the gzip PMTiles root directory, expand its 1,047 run entries across all 1,365 tile IDs, and decompress the vector tiles. Count each layer once per addressed tile when it contains a feature. Read the landcover feature tags through each layer's key and value tables. Eight layers had features. Buildings appeared only in the metadata schema. Landcover appeared in 1, 4, 16, 61, 204 and 645 tiles at zooms 0 through 5 respectively.

### Build inputs and limits of the evidence

The [reference profile](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/Basemap.java#L261-L336) at `42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123` matches the reported versions. Its [data licensing notes](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/LICENSE_DATA.md) and processing rules support the following inventory. Only a build record or equivalent evidence can establish the exact profile revision, options and input hashes used on December 6.

| Input | Evidence and remaining question |
| --- | --- |
| OpenStreetMap PBF | The embedded attribution, description and replication sequence identify OSM. ODbL 1.0. Confirm the exact PBF or replication chain and digest. |
| Natural Earth vector GeoPackage | Named in metadata. Public domain. Reference [earth](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Earth.java#L29-L49) and [water](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Water.java#L290-L327) rules use 50m through z4 and 10m at z5. Antarctic glaciation also uses Natural Earth. The public endpoint reports 5.1.2. Its historical digest remains unknown. Gazetteer versions below apply separately. |
| OSM coastline polygons | Reference land and water split 3857 archives from osmdata.openstreetmap.de are ODbL inputs. Direct polygon features start at z6 in those rules, outside this extract. No claim about their use elsewhere in the full build. |
| Daylight landcover and ESA WorldCover | [Landcover rules](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Landcover.java#L22-L55) map Daylight classes at z0–7. The observed non-glacier classes support a source beyond Antarctic ice. Evidence below supports WorldCover 2020 v100 via Daylight. Confirm the historical build inputs. |
| Place and boundary enrichment | [Places](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/layers/Places.java#L165) uses Tilezen and Natural Earth derived [places.csv](https://github.com/protomaps/basemaps/pull/452). [CountryCoder](https://github.com/protomaps/basemaps/blob/42ffaaa4a85a41bfcb23e43cc0f5b492a5eca123/tiles/src/main/java/com/protomaps/basemap/feature/CountryCoder.java#L25) reads borders.json. See the [dataset assessment](DATASETS.md) for the reference blobs and outstanding notice questions. |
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

### Other packaged inputs

- **Gazetteer.** [Source URLs, ZIP hashes and SQLite digest](../../../../../config/map-gazetteer.json) cover Natural Earth 10m populated places simple 5.1.2 and admin 0 countries 5.1.1, public domain. The manifest reports 7,600 records.
- **Glyphs.** [Asset revision](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/README.md) supplies 256 ranges each for Noto Sans Regular, Medium, Italic and Devanagari Regular v1 under the bundled OFL 1.1 notice. The [alias script](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/scripts/symlink_and_download_devanagari.sh) overrides four ranges spanning 62720–63743. Those four blobs match [PGF glyph ranges at 96cbacf](https://github.com/wipfli/pgf-glyph-ranges/tree/96cbacf2e76adaf0f111d8d082379ee018d0010a/font/NotoSansDevanagari-Regular-v1). This identifies equivalent content. The historical checkout, constituent Noto releases and [font tool](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/scripts/create_fonts.sh) version remain unknown.
- **Sprites.** The v4 light JSON and PNG pairs at 1x and 2x include Mapzen MIT attribution. See [the artwork assessment](SPRITES.md) for [additional POI icons](https://github.com/protomaps/basemaps-assets/commit/6982ef3f9749e97eaa81bf478a1d0cf3e222fa3f) and [arrows](https://github.com/protomaps/basemaps-assets/commit/b0b8302925351b0442f352a962e70b411cc76d63), including the v4 generation recipe.
- **Software.** [Frontend dependencies](../../../../../frontend/package.json) identify @protomaps/basemaps 5.7.2, pmtiles 4.5.0 and maplibre-gl 6.18.0. See [renderer notices](../../../../../frontend/public/assets/licenses) and the packaged notice inventory. Renderer versions are independent of the tile edition and extraction CLI.

### Remaining evidence and recipient access

The daily build URL returned 404. The [public equivalents](BUILD_EVIDENCE.md) support the identified profile and inputs without proving the original worker cache. If the reviewer needs more, ask the publisher for the December 6 profile commit, build flags, planet and cached input checksums, QRank date and any additional credits. Ask for the composite Noto declarations and sources of the six changed symbols if the repository evidence is insufficient.

A local preview was extracted directly from RC2. It contains the complete delivered map and adjacent notice with [SHA-256 checksums](ACCESS_SHA256SUMS). Both checks passed without app authentication. The proposed offer would provide those files at no charge without an account. Its sufficiency depends on the reviewer's identification of the relevant database under [ODbL §4.6](https://opendatacommons.org/licenses/odbl/1-0/). Actual commercial terms and live hosting are still unverified. No download service was published.

Complete the [written decision](WRITTEN_DECISION.md) under the [project licensing policy](../../../../../docs/maps/LICENSING.md) before distribution. Keep the original digest and evidence if any required changes lead to a new candidate.

## Verification and scope

The [member comparison](archive-delta.json) covers the reviewed RC1 archive and this RC2 build. Map data, glyphs, sprites and gazetteer bytes are unchanged. The adjacent notice has a new digest. Other differences include UI source and generated assets, configuration, release notes, packaging script and regenerated handbook files.

The restricted offline frontend build passed using the existing qualified npm archive and cache. The setup packager verified the extracted handbook. The [Chromium run](browser-check.json) used the packaged production UI and PMTiles with synthetic catalog responses at 1440×960, 390×844 and 320×740. The ESA credit, source and license links and expanded details fit without clipping. The run recorded no outbound requests or page errors. It checked link destinations without visiting external sites.

The [initial acceptance record](../acceptance-pending.json) remains rejected with no approval. The collector verified the sidecar and archive against the local build commit. [All seven required CI checks and policy tests passed on the merge](https://github.com/offlink-labs/offline-kit/issues/17#issuecomment-7757493154). Hardware qualification, privacy review and licensing remain separate. Prior approvals or test outcomes have not been transferred.

## Non-hardware review follow-up — 2026-12-16 UTC

The supplemental assessment below was collected before the later [build reconstruction](BUILD_EVIDENCE.md), [dataset analysis](DATASETS.md), [font checks](FONTS.md) and [sprite checks](SPRITES.md) were merged. Those sections supply the newer factual detail. The supplemental terms analysis and WorldCover/ODbL decision question remain relevant to the pending [written clearance form](WRITTEN_DECISION.md). Older request drafts and research notes are retained as dated evidence, not a claim that later work has not been completed. No licensing clearance or hardware qualification is implied by either review.


Licensing remains **HOLD**. [Terms analysis](gate-review-20261216/LICENSING_TERMS.md) adds an explicit WorldCover CC BY 4.0 / ODbL component-interaction decision, without assuming a downstream ban or automatic waiver requirement. [Asset provenance](gate-review-20261216/ASSET_PROVENANCE.md) corrects the POI-artwork citation: basemaps PR 519 concerns ranking; asset commit 6982ef3 identifies generated POI additions. The pinned assets README declares directory-specific OFL/MIT terms; it is stronger publisher-terms evidence than the older tentative issue discussion, but does not settle the complete artwork rights chain. The font recipe followed base glyph generation by 58 minutes 6 seconds; its historical source/tool revisions remain unpinned.

The [delivery inspection](gate-review-20261216/delivery-notice-review.json) confirms the complete bundled map is a plain PMTiles v3 archive member extractable without app authentication, with separate component terms preserved. No separate Terms/EULA filename was found. This does not establish the legally required access object or assess off-archive purchase/hosting terms. A [decision-response form](gate-review-20261216/DECISION_RESPONSE.md) and [unsent bounded publisher request](gate-review-20261216/PUBLISHER_REQUEST_DRAFT.md) make the remaining questions concrete.

The [exact-candidate technical privacy review](gate-review-20261216/PRIVACY_REVIEW.md) passed within its stated scope; [recorded CI](gate-review-20261216/ci-evidence.json) is complete for source-corresponding merged commit 93949f3. These technical results do not clear licensing. All RC2 hardware/manual qualification remains separate; no RC1 result is transferred. The initial collector record above remains preserved as historical evidence.
