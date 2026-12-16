# RC2 sprite provenance

The four light-theme files under `maps/packages/global-overview/sprites/v4/` in RC2 (archive SHA-256 `ef334e1256ce2b4f086509224205b02d848f53b3a07f6c715e5abadd7fff4f7e`) match the [pinned asset tree](https://github.com/protomaps/basemaps-assets/tree/028c18f713baecad011301ff7a69acc39bcc2ae7/sprites/v4) byte for byte. Each Git blob ID was recomputed over the Git blob header and uncompressed member bytes.

| File | Git blob ID |
| --- | --- |
| light.json | `a8514fd1d0b187d0a8559c7bec829866c84ea9dd` |
| light.png | `b2b90d9c21bd312e037bf0e74fb43ae6f622d1b3` |
| light@2x.json | `4e985082189a5f43408b1a49c06952cc04ed21e5` |
| light@2x.png | `a6765ac7c2b832c6d5b38f47b8f6ddf72e64d573` |

## Rights evidence

The [Protomaps license](https://github.com/protomaps/basemaps/blob/c4cac3d4b3b0c0b657bf61ebaa89659e83f4a362/LICENSE.md#visual-design) distinguishes CC0 visual design, MIT Mapzen icon derivatives and BSD-3-Clause code. [Protomaps data guidance](https://github.com/protomaps/basemaps/blob/c4cac3d4b3b0c0b657bf61ebaa89659e83f4a362/LICENSE_DATA.md#mapzen) identifies the Light and Dark POI icon source. RC2 carries the [Protomaps text](https://github.com/offlink-labs/offline-kit/blob/93949f3fee0f73f6799a5042b58bdae884432e20/frontend/public/assets/licenses/Protomaps-basemaps-LICENSE.txt) and [Mapzen MIT text](https://github.com/tangrams/icons/blob/92510779634f4a006c61ea70e50cb8c52c765a81/LICENSE.md) in the public and built frontend license directories. Preserve both. The [reference SVG](https://github.com/protomaps/basemaps/blob/c4cac3d4b3b0c0b657bf61ebaa89659e83f4a362/sprites/refill.svg) has no separate license statement.

## Artwork comparison

The [sprite recipe](https://github.com/protomaps/basemaps/tree/c4cac3d4b3b0c0b657bf61ebaa89659e83f4a362/sprites) accounts for all 53 names. Comparing its SVG with the [first Protomaps refill SVG](https://github.com/protomaps/basemaps/blob/1f03a4bd088bca2b9dac753e6fdf11ccdcfd6b5a/sprites/refill.svg), 45 symbols have path or polygon data strings present in the earlier file. Two other groups, bench and generic_shield-2char, match after whitespace removal. This checks geometry reuse, without establishing the historical raster build or ownership. [PR 488](https://github.com/protomaps/basemaps/pull/488/files) mapped capital-s to capital. [PR 519](https://github.com/protomaps/basemaps/pull/519/files) changed sprite flavor selection. Neither introduced new source SVG artwork. [PR 518](https://github.com/protomaps/basemaps/pull/518/files) normalized US interstate group IDs.

The remaining six symbols have new geometry. The [one-way arrow change](https://github.com/protomaps/basemaps/commit/185fac10166e344eee676318cecd7c62fadde9ca) reshaped an existing polygon. The [Netherlands change](https://github.com/protomaps/basemaps/commit/2c0e927132ef94c76417937b31c755d23f443f77) introduced five NL:S-road shield paths. Ask the reviewer to record whether existing style and icon grants cover these contributions and whether any additional source terms apply. If the available record is insufficient, seek upstream confirmation for these six symbols or replace them with documented artwork and regenerate the affected evidence. No separate grant or clearance is asserted here.

## License at the time of the artwork changes

The [arrow tree](https://api.github.com/repos/protomaps/basemaps/git/trees/185fac10166e344eee676318cecd7c62fadde9ca), [shield tree](https://api.github.com/repos/protomaps/basemaps/git/trees/2c0e927132ef94c76417937b31c755d23f443f77) and [recipe tree](https://api.github.com/repos/protomaps/basemaps/git/trees/c4cac3d4b3b0c0b657bf61ebaa89659e83f4a362) all carry the same LICENSE.md blob `8441b0881b14c8c2f0184f50ca8ec2f138d9438e`. RC2 includes its text with a source line. [GitHub terms D.6](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#6-contributions-under-repository-license) support treating contributions as covered by repository terms unless a separate agreement controls. This is supporting evidence for the six additions. The current terms alone cannot establish historic agreements, identify the origin of every shape or determine which of the mixed grants applies. Retain both notices and record the reviewer's conclusion on the six additions.
