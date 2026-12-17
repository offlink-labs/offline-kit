# RC2 glyph and sprite provenance follow-up

Technical evidence review, 2026-12-16 UTC. No licensing clearance, approval, hardware qualification or release authorization. GitHub authenticated login was verified as `arelis-offlink` before upstream reads. No USB access, upstream-code execution, maintainer contact or external writes occurred during the research subtask. This document is now published as decision support. Bounded GitHub JSON/text reads were well below 25 MB.

Scope: RC2 archive `ef334e1256ce2b4f086509224205b02d848f53b3a07f6c715e5abadd7fff4f7e`. These follow-ups supplement the existing byte-matching observations; they do not independently rehash the archive.

## Concrete correction: PR 519 is not sprite artwork

[basemaps PR 519](https://github.com/protomaps/basemaps/pull/519) implements Wikidata-based grading for POIs based on kind. Its changed-file list has no `sprites/refill.svg` change. It should not be used as the POI-artwork provenance request in LICENSE_DECISION.md. The already-linked [asset commit 6982ef3](https://github.com/protomaps/basemaps-assets/commit/6982ef3f9749e97eaa81bf478a1d0cf3e222fa3f) is explicitly titled “add more POI icons” and changes generated sprite sheets. Retain that output reference, but seek the corresponding vector-art revision and rights rather than treating PR 519 as its source.

## Asset licensing is more specific than an umbrella software license

The [assets README at the exact pinned revision](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/README.md#license) explicitly assigns fonts to SIL OFL and sprites to derivatives of MIT-licensed tangrams/icons. This closes the narrower question of what the publisher declares for the sprite directory at the pinned revision. It is stronger and more current evidence than the earlier tentative issue comment about a possible Creative Commons variant.

The [basemaps LICENSE at the reference sprite-generator revision](https://github.com/protomaps/basemaps/blob/c4cac3d4b3b0c0b657bf61ebaa89659e83f4a362/LICENSE.md) separately identifies BSD code, CC0 basemap visual design, and certain Mapzen icon derivatives under MIT. This is not a single umbrella BSD or MIT grant for every item. The assets maintainer’s [issue 2 discussion](https://github.com/protomaps/basemaps-assets/issues/2) expressly distinguishes per-asset licensing and says there is no root umbrella license.

RC2's tracked renderer-license files already preserve the Mapzen 2017 MIT notice (`Map-sprites-LICENSE.txt`) and the separate basemaps notice with Mapzen 2015–2018 and Linux Foundation 2019 statements (`Protomaps-basemaps-LICENSE.txt`). No newly discovered missing Linux Foundation notice was established by this review.

Remaining: a publisher declaration identifies offered terms, but it does not alone establish every added icon's source/rights chain. Keep classification/clearance with the qualified reviewer; do not extend the software BSD grant to artwork or silently treat every addition as original Mapzen art.

## Source changes discriminate the additions

- [PR 488](https://github.com/protomaps/basemaps/pull/488) maps `capital-s` to `capital`, adds capital flavor entries, and depends on [assets PR 12](https://github.com/protomaps/basemaps-assets/pull/12). The latter updates generated outputs; it does not supply a separate artwork-permission statement.
- [PR 501](https://github.com/protomaps/basemaps/pull/501) adds the arrow to the vector source and flavor files. Its discussion describes scaling and design changes. [Asset commit b0b830](https://github.com/protomaps/basemaps-assets/commit/b0b8302925351b0442f352a962e70b411cc76d63) explicitly identifies the arrow as coming from PR 501. This establishes an upstream output-to-source connection rather than an unidentified arrow addition. It is not evidence of a separate source license overriding the pinned README.
- [PR 518](https://github.com/protomaps/basemaps/pull/518) implements region-aware shields and changes vector group names, including US interstate shields. Its body/discussion supplies no separate artwork-rights statement. Preserve the distinction between identifying the source change and clearing all trademark/other rights.

No upstream generator was executed, so this review does not claim raster regeneration or PNG-to-SVG reproducibility beyond the existing packet's symbol-inventory checks.

## Font recipe chronology narrows the gap

The [base font commit 783bec2](https://github.com/protomaps/basemaps-assets/commit/783bec243c2c206dc9ba4bac5afe564ca03c140d) was committed on 2023-10-29 at 16:31:51 UTC. The [creation script commit 7cbc492](https://github.com/protomaps/basemaps-assets/commit/7cbc49210294f26e4fd9a130276337c775850fcd) followed at 17:29:57 UTC on the same day. Thus “postdates” should not imply a long historical gap: it is 58 minutes 6 seconds later.

The script names the unhinted TTF tree `notofonts.github.io-main/fonts/` and invokes font-maker without a pinned version. It lists concrete constituent script/font families for Regular and Medium; Italic uses the NotoSans italic file. Together with the pinned [assets README](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/README.md), this establishes the declared source family and generation tool route, not exact original TTF releases, checkout digest or font-maker build. Do not infer a historical `main` revision from current contents or claim deterministic regeneration.

The prior 768 base-glyph matches and four Devanagari override matches remain useful delivered-byte provenance. The new chronology/recipe facts narrow the publisher request to original Noto checkout/TTF digests and font-maker version/options; exact production encoding ZIP/flags remain separate questions.

## Suggested packet changes and disposition

1. Replace the misleading PR 519 artwork citation with the actual generated-asset commit, explicitly marking missing corresponding vector/source rights evidence.
2. Cite the pinned assets README as the publisher’s directory-specific OFL/MIT declaration and distinguish it from historical issue discussion and the basemap CC0 visual-design statement.
3. Record the same-day font recipe chronology and unpinned source/tool variables.
4. Retain the hold for qualified review, historical build manifest, complete dataset/artwork provenance and the written hash-specific decision. None of these findings requires changing RC2 shipped bytes by itself; any notice correction later must create a new archive identity and scoped reassessment.
