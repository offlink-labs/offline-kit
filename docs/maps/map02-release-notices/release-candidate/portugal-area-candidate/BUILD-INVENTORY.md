# Build inventory and unresolved release facts

The published build index confirms 20261116, schema 4.15.2, source size and BLAKE3 in SOURCE-BUILD.json. It does not identify the basemap Git commit, input checksums or Natural Earth/WorldCover input editions. The metadata Planetiler commit identifies the generator, not necessarily the basemap profile. A guessed v4.15.2 Git tag was unavailable and is not used as provenance.

| Component | Evidence and notice treatment | Remaining proof |
| --- | --- | --- |
| OpenStreetMap | Candidate metadata gives replication time 2026-11-16T04:00:00Z; preserve OSM attribution and ODbL text | Counsel's exact-archive classification and access conditions |
| Natural Earth | Explicitly named in candidate descriptions; upstream inventory includes public-domain declaration | Exact release and datasets used in this build |
| OSM coastline water/earth | Pinned upstream default inventory identifies osmdata.openstreetmap.de and osmcoastline | Exact input edition/checksum for 20261116 |
| ESA WorldCover / Daylight landcover | Candidate has landcover layer; pinned inventory identifies ESA-derived source and CC-BY 4.0 | Exact product year/version and processing chain; then select the year-specific ESA attribution from its captured source page |
| Tilezen minzoom | Pinned inventory says country minzoom derives from Tilezen | Exact source revision and applicable license notice |
| Mapzen icons, renderer and fonts | Existing viewer notice materials preserved separately from tile data | Confirm shipped style/sprite/font versions against complete app dependency inventory |

The pinned upstream inventory at commit 64e5544d47521ea4fc199ba3e417faa60cd476e7 is a verifiable inventory reference, not a verified build commit. Including every possible attribution is not a substitute for identifying the actual inputs. The complete-build-notices gate remains false.
