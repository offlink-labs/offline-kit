# RC2 licensing decision support — terms review

Reviewed 2026-12-16 UTC. **HOLD remains.** This is technical decision support, not qualified legal clearance, final acceptance or publication authority. During the review subtask, no USB access, upstream code execution, large downloads, external messages or settings changes were performed. This document is now published as decision support. The GitHub login was verified as the approved account before repository work.

Scope: the recorded RC2 archive SHA-256 `ef334e1256ce2b4f086509224205b02d848f53b3a07f6c715e5abadd7fff4f7e`, map `3ee47d0c5a3daa80fae7d41994d88b4981e3458295425cc640b81771f053ec67`, notice `9454061175f4a384746bba93db46d77e887dd2b50b3426c3e460cbefb7670ffe`. I reviewed the existing packet and notice text; I did not independently rehash the archive in this subtask. RC1 physical qualification does not transfer.

## Findings that refine the decision

1. **Classification remains a decision, not a missing technical label.** Protomaps explicitly calls its upstream basemap a Produced Work, supports maxzoom extracts, and warns against depending on daily URLs. That source guidance supports the extraction workflow, but it does not independently classify the downstream queryable file. [Protomaps downloads](https://docs.protomaps.com/basemaps/downloads)

   OSMF's endorsed guideline uses intended original-data extraction to distinguish database from Produced Work. Record the actual delivery/use: a machine-readable PMTiles file, coordinate retrieval, extraction tools and end-user reuse. The project's preliminary regional posture is relevant, but its documented counsel hold does not become worldwide RC2 clearance. [Produced Work guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline)

2. **The required access object must be named.** ODbL §4.6 offers alternatives: the entire derivative database or complete alterations/method including added contents. Internet access is free; physical production charges are bounded. It does not categorically require downloading the entire upstream planet. Notices/share-alike duties depend on classification. Sections 4.7–4.8 preserve recipient rights; authentication is expressly possible if rights remain intact. The completed z0–5 file is a concrete offer candidate, but a reviewer must determine whether that delivered object meets the applicable obligation. [ODbL §§4.2–4.8](https://opendatacommons.org/licenses/odbl/1-0/)

3. **New question: separate WorldCover rights from OSM database rights.** Adding the ESA credit resolves a specific attribution omission; it does not settle license interaction. OSMF's LWG flags attribution and technological-measure differences when CC BY 4.0 data is imported into OSM. That policy concerns OSM imports, so it is not an automatic ban on this downstream combined archive. [LWG compatibility explanation](https://blog.openstreetmap.org/2017/03/17/use-of-cc-by-data/), [OSMF compatibility guidance](https://osmfoundation.org/wiki/Licence/Licence_Compatibility)

   Ask whether WorldCover-derived landcover remains a distinct component/feature type or has been integrated with OSM data for the same features. OSMF's horizontal-layer guideline distinguishes wholly non-OSM feature types from interactions with OSM; moving content into another named layer alone does not settle that distinction. This guidance primarily addresses visual maps and must be applied cautiously to the archive's database structure. [Horizontal Map Layers guideline](https://osmfoundation.org/wiki/Licence/Community_Guidelines/Horizontal_Map_Layers_-_Guideline)

   The reviewer should address ODbL §4.4(d), collective-database treatment, and whether any additional permission is needed. Do not mechanically demand an ESA waiver merely because OSMF uses one for imports, and do not declare compatibility merely because both sources permit commercial use.

4. **CC BY conditions must remain component-specific.** CC BY 4.0 permits sharing/adaptation and requires preserving supplied attribution/license/disclaimer information, identifying modifications and retaining earlier modification indications. Its downstream restriction prohibition and adapter-license rule require attention to actual delivery controls and terms. Database rights are addressed separately in §4. The packet's WorldCover edition, data link, credit and multistage adaptation summary are relevant evidence; no independent conclusion about the historical production input follows from their presence. [CC BY 4.0 legal code §§2–4](https://creativecommons.org/licenses/by/4.0/legalcode.en)

   ESA identifies WorldCover 2020/v100 separately from 2021/v200, prescribes a year-specific map credit and identifies CC BY 4.0. The RC2 notice's 2020 framing is consistent with the packet's Daylight evidence. This settles the cited edition/credit rationale, not every provenance gap. [ESA data-access and attribution instructions](https://esa-worldcover.org/en/data-access)

5. **Historical hashes and legal duties are distinct evidence categories.** Exact upstream build hashes improve chain-of-custody and satisfy this repository's review policy. The license texts reviewed do not independently establish a universal requirement to reconstruct every compiler, font tool or source edition. For each missing fact, the reviewer should say whether it affects rights identity, notice sufficiency, the selected access-offer route, or only reproducibility. Record unavailable information and its disposition; do not silently waive project policy or present a current reference build as historical proof.

6. **Delivered notices are not the final customer terms.** The local notice says component licenses survive application AGPL and preserve redistribution notices. No app-purchase agreement, final hosted-map delivery controls or final customer contract was assessed here. A proposed public account-independent copy is useful preparation, but it is not an implemented, verified offer. No hosting or publication should be undertaken to manufacture gate evidence while approval is absent.

## Concrete additions to the written decision form

- Classification and intended-use rationale for this exact delivered object, with treatment of distinct data components.
- Exact §4.6 object and distribution method; if relying on an alteration method, enumerate missing required inputs rather than assuming the maxzoom command is sufficient.
- CC BY/ODbL compatibility disposition for WorldCover, including component/layer treatment, attribution and technological restrictions; identify any necessary permission precisely.
- Missing-provenance table with one row per input: rights source, evidence found, unresolved fact, consequence and disposition. Preserve historical unknowns explicitly.
- Final recipient terms and implemented access path, checked for preservation of both database and component rights.
- Hash-bound conclusion with reviewer role, date, conditions, evidence references and explicit hold/clearance. Approval remains unset until the separate final acceptance process.

No legal gate is marked passed by this review. This adds a concrete cross-license decision question and prevents overbroad claims about mandatory full-planet downloads, blanket authentication bans, automatically required waivers, or historical source reconstruction.
