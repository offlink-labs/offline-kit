# Refresh a regional map catalog

Check the catalog’s source, edition, archive and member hashes before enabling an entry. Keep attribution in the viewer and screenshots. The regional pilot downloads provider originals explicitly. It does not establish permission to mirror them.

## Verify a replacement

Suspend entries whose source failed or changed. Review the replacement and repeat [archive and viewer checks](../testing.md#replay-a-map-candidate). Preserve installed maps and receipts. A matching observed digest alone does not authorize a new edition.

## Update or roll back

Stop the pilot. Obtain the newer catalog and compare its SHA-256 with the trusted release record. From the kit, substitute the file and digest.

```sh
python3 scripts/update_map_catalog.py FILE --sha256 DIGEST
```

The importer requires the expected digest, valid schema and provider, and an increasing revision. For rollback, publish the known-good entries under a higher revision. Retain the bundled catalog when no update is available. No startup fetch occurs.

The [pilot record](MAP_15.reference.md) retains the December 9 scope, attribution and validation limits. Recheck distribution terms before expanding providers or redistribution.

## Discover local candidates

Use reviewed local provider snapshots. This command prints a pending queue and
makes no remote request, scheduled job or production catalog change.

```sh
python3 scripts/discover_map_packs.py index.json
```

Supply one or more snapshots. Geofabrik-style FeatureCollections use `properties.id`,
`name` and `urls.pbf`. Normalized indexes use `provider_id` and entries with `id`,
`name`, `format`, `source_url` and optional `edition`. Each input is limited to 2 MiB;
split larger snapshots first. Conflicting identities fail and candidates remain
disabled until separately reviewed. The [regional contract](MAP_13.reference.md)
records compatibility, receipt identity and storage calculations.
