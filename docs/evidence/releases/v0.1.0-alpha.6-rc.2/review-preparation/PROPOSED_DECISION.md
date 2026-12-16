# Proposed RC2 worldwide map licensing decision

**Unsigned draft for qualified reviewer approval. Current disposition remains held for written clearance.** The findings below are recommendations. No reviewer has adopted them. Complete and authenticate the [written record](WRITTEN_DECISION.md) after resolving the marked items. Release acceptance and publication approval are separate.

## Objects and scope

| Reviewed object | SHA-256 |
| --- | --- |
| offline-kit-alpha6-rc2.tar.gz | `ef334e1256ce2b4f086509224205b02d848f53b3a07f6c715e5abadd7fff4f7e` |
| world.pmtiles | `3ee47d0c5a3daa80fae7d41994d88b4981e3458295425cc640b81771f053ec67` |
| Adjacent NOTICE.md | `9454061175f4a384746bba93db46d77e887dd2b50b3426c3e460cbefb7670ffe` |

The proposed scope is the exact worldwide zoom 0–5 overview in the downloadable kit and supported offline media. Regional packs, optional models and subsequent artifacts are excluded. The packet was merged in [PR #33](https://github.com/offlink-labs/offline-kit/pull/33). Later runtime changes do not qualify a new archive or extend this decision to it.

## Proposed findings on evidence and notices

| Topic | Proposed finding for adoption | Qualified reviewer approval required |
| --- | --- | --- |
| [Build reconstruction](BUILD_EVIDENCE.md) | Accept the matching 4.15.2 profile tree, generator, OSM state and identified public input editions as credible source-lineage evidence. | Decide whether it suffices for the identified database and access offer. Record the unverified invocation, historical cache and full PBF digest. No exact reproduction or complete upstream transformation is established. |
| [Dataset reconstruction](DATASETS.md) | Accept the 7,542 reference label rows as accounted for. The 57 national-park feature occurrences do not receive a direct QRank override in the matching profile. | Determine whether Tilezen or CountryCoder material requires additional notices or rights evidence. The finding does not exclude all historical QRank influence. |
| Natural Earth and gazetteer | Accept the documented public-domain treatment of identified Natural Earth material and preserve provenance records. | Confirm source identification and any separately licensed contents. The tile-source reconstruction and gazetteer versions are distinct. |
| WorldCover via Daylight | Accept the 2020 v100 identification and the implemented ESA credit and adaptation account as supporting compliance. | Confirm the supplied credits and placement satisfy [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/legalcode.en), including retention of earlier modifications and any applicable intermediary credit. |
| [Application fonts](FONTS.md) | Accept four unchanged binaries and their matching notices as substantial evidence of the recorded OFL permissions. | Confirm copyright, license, reserved-name and use conditions under [OFL 1.1](https://openfontlicense.org/open-font-license-official-text/). |
| Composite Noto glyphs | Accept the 1,024 exact upstream matches and publisher's OFL statement as substantial provenance evidence. Missing historical compiler or TTF versions are reproducibility limitations. | Determine whether constituent copyright and reserved-name declarations are sufficiently covered, including effects of conversion and composition. Request specific missing declarations if needed. |
| [Sprites](SPRITES.md) | Accept four exact atlas matches, 53 traced names and the preserved style and icon license texts. Both commits changing six shapes carry the same LICENSE.md text packaged in RC2. | Identify the applicable grant for the arrow and five Dutch shields and decide whether any additional artwork rights need confirmation. License-file matches do not prove every contributor's underlying rights. |
| Other software | Preserve separately packaged software licenses and the [notice inventory](component-notices.json). | Confirm obligations for the intended software delivery, including any source obligations. This map decision does not clear the application or unrelated third-party components. |

**Proposed reviewer language.** “I accept the identified public equivalents for the scope stated here, subject to the explicitly recorded conditions. My acceptance does not certify the original production cache or reproducibility. Any additional evidence or notice correction I require is listed in the conditions register.”

## Proposed ODbL finding

Treat the queryable extract as a Derivative Database for planning. Recipients receive vector tiles and can extract data. The [OSMF guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline) supports considering intended extraction. Protomaps' Produced Work description remains relevant. **Qualified approval required** for classification, layer treatment and any underlying database obligations.

Retain ODbL 1.0 and notices for the OSM-derived database, visible OSM attribution and separate component terms. Offer the complete required machine-readable object. [ODbL §4.6](https://opendatacommons.org/licenses/odbl/1-0/) permits the entire relevant derivative database or all alterations or their complete method, including added contents. The final extraction command documents only the last step.

**Qualified approval required.** Decide whether the delivered PMTiles file is the relevant complete database. If insufficient, identify the precise additional object or complete alteration materials. The bundled file and proposed free download are the preferred implementation subject to that finding. No automatic full-planet requirement is proposed.

## Proposed recipient rights and access arrangement

Use the following customer wording only after reconciliation with the actual contract.

> The map data and included third-party materials retain their applicable licenses. Application purchase, account, subscription and support conditions do not reduce the rights those licenses grant you to use, copy, modify or redistribute those materials. Preserve required notices and attribution. The accompanying map notice identifies the applicable terms and access information.

**Qualified approval required.** Review the actual terms version, controls and delivery paths against ODbL §§4.7–4.8. Authentication can be compatible with preserved rights. Where a restricted copy is provided, assess any unrestricted parallel copy and its practical accessibility. The proposed account-independent download is an implementation choice.

The [local access preview checksums](ACCESS_SHA256SUMS) establish byte identity only. Before distribution, verify the approved object, notice and offer URL, complete download, hash and recipient access. Keep required internet delivery free. No live offer, retention period or customer contract has been verified.

## Proposed commercial scope

The ODbL grant and CC BY permit commercial use subject to their conditions. Natural Earth's [terms](https://www.naturalearthdata.com/about/terms-of-use/) cover public-domain data. Separate component and other applicable rights still require assessment.

**Qualified approval required.** Specify territories, channels, offline media, online delivery, any limitations and the legally required access duration. Do not infer worldwide clearance solely from a license's commercial-use permission.

**Product and operations approval required.** Adopt a feasible hosting and retention commitment and name the accountable role. Define how complete downloads, checksum matches, notice access and broken links will be checked. This draft supplies no arbitrary expiry, service-level promise or approved hosting endpoint.

## Conditions register for the written decision

Each row is pending. A recommendation becomes a finding only when adopted by the qualified reviewer. The proposed role assignments below require confirmation.

| ID | Required decision or evidence | Proposed responsible role | Timing and closure evidence |
| --- | --- | --- | --- |
| C1 | Adopt classification and identify the §4.6 object. Accept or reject the public source equivalents. | Qualified licensing reviewer | Before relevant distribution. Written reasons and any additional source requirements. |
| C2 | Resolve component rights and notice sufficiency, including Noto, six shapes, Tilezen and CountryCoder. | Qualified reviewer with source-maintenance support | Before the affected distribution. Explicit dispositions or additional declarations and verified notice changes. |
| C3 | Approve actual customer terms and technical controls. | Qualified reviewer and product owner | Before public distribution, including free delivery. Terms version, delivery configuration and any required carve-outs. |
| C4 | Approve legal offer duration and operational commitment. Verify the live offer. | Qualified reviewer and operations owner | Before relying on the offer. Approved URL, downloaded hashes, notices and availability commitment. |
| C5 | Adopt final disposition for all three hashes and resolve material conditions. | Qualified reviewer | Authenticated decision reference and completed [written record](WRITTEN_DECISION.md). |

**Recommended disposition today — hold.** A reviewer may adopt a conditional decision with precise conditions and timing. A material unresolved grant or access obligation keeps the affected distribution on hold. If any packaged bytes change to satisfy a condition, calculate new hashes and reassess the affected evidence and decision.

Reviewer capacity, date, signature and actual decision remain pending. No source publisher or lawyer has been contacted for this draft.
