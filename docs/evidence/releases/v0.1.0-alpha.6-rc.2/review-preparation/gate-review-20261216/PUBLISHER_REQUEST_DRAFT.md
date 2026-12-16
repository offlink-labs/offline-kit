# Historical source request — draft, not sent

Recipient role: Protomaps build operator or appropriate asset maintainer. No maintainer or counsel was contacted by this review.

We are reviewing an existing Protomaps Basemap 4.15.2 z0–5 extract from the daily object `20261206.pmtiles`, OSM hourly sequence 124749 at `2026-12-06T04:00:00Z`. The delivered extract is 15,057,755 bytes, SHA-256 `3ee47d0c5a3daa80fae7d41994d88b4981e3458295425cc640b81771f053ec67`. Its metadata names Planetiler 0.10.2 (`0e5588c4a6e8c29a270a33afe8df62027d889604`); this identifies the tool, not the basemap profile revision.

Could you point to an existing manifest or equivalent historical evidence for:

1. The December 6 profile revision, invocation/options and input identifiers/hashes, including OSM replication/PBF, Natural Earth GeoPackage, Daylight/WorldCover, enrichment borders/places, QRank and PGF inputs.
2. The original Noto checkout/TTF versions and font-maker version/options underlying the 2023-10-29 glyph outputs. The public recipe was committed 58 minutes 6 seconds after the base glyph commit but leaves source/tool revisions unpinned.
3. The vector-art/source revisions and applicable rights for added capital, arrow, shield and POI symbols in the pinned v4 sprite outputs. Asset commit `b0b830` links arrows to basemaps PR 501; commit `6982ef3` identifies added POI outputs. Basemaps PR 519 is a ranking change, not the artwork source.
4. Any authoritative component-specific attribution/adaptation guidance for the exact inputs. The pinned assets README's OFL/MIT declarations and the separate code/design licenses are already recorded.

Existing public links, small manifests and identity/hash information are sufficient; this request does not seek a planet dataset or large binary transfer. If records are unavailable, a precise statement of what is known and unknown will help the qualified reviewer distinguish rights/source questions from reproducibility gaps. This is not a request to represent downstream legal clearance or approve our distribution.
