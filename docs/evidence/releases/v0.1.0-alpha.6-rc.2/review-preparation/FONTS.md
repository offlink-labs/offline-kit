# RC2 font and glyph evidence

Scope is the local archive `offline-kit-alpha6-rc2.tar.gz`, SHA-256 `ef334e1256ce2b4f086509224205b02d848f53b3a07f6c715e5abadd7fff4f7e`. Recomputed this digest before reading members. For each match below, computed Git blob SHA-1 over the Git header and exact member bytes and compared with upstream tree entries. No upstream build was executed.

## Worldwide overview glyphs

All 1,024 PBF files under `maps/packages/global-overview/fonts/` matched the [pinned Protomaps assets](https://github.com/protomaps/basemaps-assets/tree/028c18f713baecad011301ff7a69acc39bcc2ae7/fonts) after resolving the published aliases.

| Files | Comparison |
| --- | --- |
| 768 | All 256 ranges for each of Noto Sans Regular, Italic and Medium also matched the [earlier Sans directories](https://github.com/protomaps/basemaps-assets/tree/783bec243c2c206dc9ba4bac5afe564ca03c140d/fonts) after accounting for the rename. |
| 252 | Each Devanagari alias blob matched the literal relative path to the same Regular range. Each delivered file matched the target bytes. |
| 4 | The four 256-code-point ranges from 62720 through 63743 also matched the [PGF Devanagari v1 files](https://github.com/wipfli/pgf-glyph-ranges/tree/96cbacf2e76adaf0f111d8d082379ee018d0010a/font/NotoSansDevanagari-Regular-v1). |

The [pinned OFL.txt](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/fonts/OFL.txt) matches the adjacent 4,374-byte notice, SHA-256 `7713cfc8e3c36d5ec4aa3d6cffe7500a1b3310f8a86d914b8ea09c2a9dee7c2d`. It names the Noto Project Authors, 2022, includes OFL 1.1 and specifies no reserved name in the header. The maintainer confirms [OFL origins](https://github.com/protomaps/basemaps-assets/issues/2#issuecomment-1884879867) and distinguishes [asset-specific licensing](https://github.com/protomaps/basemaps-assets/issues/2#issuecomment-1890303203). The [font-generation script](https://github.com/protomaps/basemaps-assets/blob/028c18f713baecad011301ff7a69acc39bcc2ae7/scripts/create_fonts.sh) is supporting context. It cannot prove which historical TTF releases or font-maker binary produced these ranges.

## Application fonts

The source and production copies of [Poppins Medium and SemiBold](https://github.com/google/fonts/tree/2e5fa2e951237b6ae65f705693d12ca76a7f78c8/ofl/poppins), [Lexend variable](https://github.com/google/fonts/tree/2e5fa2e951237b6ae65f705693d12ca76a7f78c8/ofl/lexend) and [JetBrains Mono variable](https://github.com/google/fonts/tree/2e5fa2e951237b6ae65f705693d12ca76a7f78c8/ofl/jetbrainsmono) all matched the respective pinned Google Fonts blobs. All nine corresponding OFL copies across source, public and production license directories also matched. The Lexend notice retains the reserved name “RevReading Lexend”. The font binaries are unchanged.

## Reviewer disposition requested

The [OFL 1.1 conditions](https://openfontlicense.org/open-font-license-official-text/) and [SIL FAQ](https://openfontlicense.org/ofl-faq/) address bundling, notices, modified fonts, reserved names, endorsement and retention of the font license. The license does not expressly require a historical compiler version or a source-font release manifest. Those details remain reproducibility gaps. The kit distributes the pinned glyph files with their notice. Treat conversion to glyphs as a possible upstream modification when assessing name and notice requirements.

Please record whether the matching upstream notice and maintainer statement sufficiently cover the composite Noto ranges. If more evidence is needed, request the original copyright and reserved-name declarations for the constituent fonts from the asset publisher. Matching output bytes alone cannot establish those historical declarations. This assessment grants no distribution approval.
