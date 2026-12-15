# Regional pilot 1 · December 9, 2026

Revision 4 offers the December 7 BBBike Shortbread editions of Andorra,
Liechtenstein, Malta and Monaco. This opt-in preview covers display only.
It does not enable routing, address search or the separate hosted pack catalog.

## Distribution

Each user explicitly downloads the original from [BBBike](https://data.bbbike.org/osm/).
No regional archive is bundled, proxied or mirrored. The catalog identifies
the original provider, source page, archive member, size, SHA-256 for both
files, snapshot and credits. Retain attribution for OpenStreetMap contributors
([ODbL 1.0](https://www.openstreetmap.org/copyright)), BBBike extracts and
systemed/BBBike style in the viewer and screenshots. Direct use does not
establish permission to mirror these files. Recheck terms before expansion.

## Verification and recovery

Four original ZIPs matched the reviewed digests. Checked inner PMTiles files,
bounds, sampled street and label layers, download, install, local range reads
and rendered views after restart with external connections denied on a 24 GB
Apple silicon Mac. Monaco opens on the city because the file extends out to sea.
General release still needs 8 GB M1 testing and independent review.

The website's daily edition check flags provider failures and changed files.
Downloads fail closed on mismatches. Suspend affected entries in a newer
revision, review replacements and repeat the offline checks before enabling.
Do not overwrite an installed map or promote an observed digest automatically.

For an explicit refresh, stop the pilot, download a newer catalog from
offlinekit.org and check the SHA-256 independently against GitHub release notes.
Run `python3 scripts/update_map_catalog.py FILE --sha256 DIGEST` from the kit.
The importer requires a trusted digest, valid schema, provider and increasing
revision. To roll back publish the known good entries with a higher revision.
Retain the bundled catalog if no update is available. No startup fetch occurs.
