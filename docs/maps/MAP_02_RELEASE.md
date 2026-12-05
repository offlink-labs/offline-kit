# MAP-02 release procedure

Status: technical acceptance completed on 2026-11-22; publication remains blocked on final hash-specific counsel clearance and complete build-specific notices/access offer. See the [current release checklist](../evidence/maps/map02/RELEASE_READINESS.md). The [release plan](../evidence/maps/map02/release-plan.json)
is an engineering staging artifact, not an application catalog or approval.
Its three archive sizes and hashes were checked against the temporary candidates
on 2026-11-20. Planned URLs are not live download links.

The [release-plan validation report](../evidence/maps/map02/release-plan-validation.json)
records successful PMTiles structural verification and agreement between each
archive's size, hash, bounds and zoom limits and the planned release entry.
It also confirms URL/key consistency and an empty production catalog. These
checks do not grant release approval or validate rendered seams or devices.

Object keys use `regions/<package-id>/<edition>/<sha256>/region.pmtiles`.
The full digest makes each URL immutable. Changed archive bytes require a new
hash, URL, review and manifest. Never overwrite an existing release object.

1. Preserve counsel's written decision for each listed hash. Resolve the exact
   source component inventory, attribution, license notices and any database
   or extraction-method access offer. Archive metadata alone does not establish
   a complete component inventory.
2. Finish the network-isolated browser trace, seam review and target-device
   acceptance. Record actual hardware, numeric performance results and failures.
   The local missing/corrupt Atlanta recovery check is recorded separately.
3. Assemble the approved notices and reproducible extraction recipe beside each
   archive. Finalize their contents and public locations against counsel's
   decision before uploading anything. Record hashes for these accompanying files.
4. Recheck all archive hashes and sizes, then upload the approved objects and
   required notice/access files to the configured R2 bucket at the planned keys.
5. Check public unauthenticated GET and HEAD, a byte-range GET returning 206
   with correct Content-Range, browser CORS, and a full-download SHA-256. Compare
   retrieved range bytes with the exact local archive. Record the responses.
6. Populate the trusted production catalog with approved download URLs, accurate
   rectangular coverage disclosures, notices and exact checksums. Exercise an
   install from the public host before accepting the release.

If delivery verification fails, keep the production catalog empty. If a release
must be withdrawn, remove its catalog entry and review continued access to any
required license/source offer with counsel before removing public objects.

The production catalog remains `config/map-package-catalog.json`. It is empty;
the release plan is not consumed by the application.

## Repeatable local prepublication check

Run from the repository root with the previously verified local PMTiles CLI and
explicit paths to the three candidate archives. This command reads local files
only; it does not download, upload, edit the catalog or change gate declarations.
Replace the temporary staging directory if the candidates have moved.

```bash
python3 scripts/validate_map02_release.py \
  --plan docs/evidence/maps/map02/release-plan.json \
  --catalog config/map-package-catalog.json \
  --pmtiles /private/tmp/offline-kit-map02-2026-11-18/cli/pmtiles \
  --archive atlanta-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/atlanta.pmtiles \
  --archive valencia-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/valencia.pmtiles \
  --archive portugal-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/portugal.pmtiles
```

Exit 0 means local integrity and plan checks passed; exit 1 means a local check
or input failed. The JSON output lists pending release gates separately. Missing
gates and values other than boolean `true` remain pending. Even an all-true gate
list does not authorize publication: the validator cannot authenticate counsel's
approval or device evidence. This prepublication command requires the production
catalog to remain empty and is not a post-release catalog validator.

On 2026-11-21, all three real candidates passed this command. All five release
gates remain pending. The updated report is linked above. Regression coverage:
`python3 -m unittest tests.test_map02_release tests.test_map_packages -q`
passed 32 tests, including synthetic tampering, metadata/URL mismatch, structural
failure, missing files, unsafe identifiers and false/missing gate declarations.
No archive bytes were changed and no objects were published.


Additional local validation commands are recorded in the
[real-candidate recovery rehearsal](../evidence/maps/map02/2026-11-21/recovery/README.md)
and [fixed-view label/seam review](../evidence/maps/map02/2026-11-21/label-fix/README.md).
These results supplement the prepublication integrity check; they do not turn
its gate declarations into release approval.

## Prepared handoff material

- [M1 step-by-step acceptance instructions](MAP_02_M1_ACCEPTANCE.md), including
  prerequisites, checksum preflight, physical disconnection, resource/browser
  collection, manual recovery and network restoration.
- [Draft release-notice packet](map02-release-notices/README.md), with exact
  recorded extraction commands, local license materials, archive metadata and
  explicit unresolved build/legal questions. It is not approved for publication.
- [Package preparation evidence](../evidence/maps/map02/2026-11-21/m1-package/README.md).

## Delivery verification after approved publication

A prepared [HTTP verifier and local fixture evidence](../evidence/maps/map02/2026-11-21/delivery-verifier/README.md)
check the published objects against the exact local candidates. This is separate
from `validate_map02_release.py`, which checks the still-empty prepublication
catalog. First record actual counsel/device/product approval and complete the
notices; only then update gate declarations, publish the approved files, and run:

```bash
python3 scripts/validate_map02_delivery.py \
  --plan docs/evidence/maps/map02/release-plan.json \
  --archive atlanta-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/atlanta.pmtiles \
  --archive valencia-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/valencia.pmtiles \
  --archive portugal-area-candidate=/private/tmp/offline-kit-map02-2026-11-18/portugal.pmtiles \
  --confirm-approved-publication
```

Adjust local paths if the archives moved. Save its JSON output as dated evidence.
The command currently refuses to contact the host because release gates are
open. It never uploads files or edits the catalog. A transport pass does not
replace a real browser CORS/install check or approval of notice/access files.
