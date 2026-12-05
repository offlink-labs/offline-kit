# M4 completion checklist

This checklist is the completion gate for Maps, Travel, and Emergency Data.
Each completed item needs a local command/test result and provenance record.

## Regional maps

| Region | Raw source | Derived GeoPackage | Provenance and hash | Offline place query |
| --- | --- | --- | --- | --- |
| Georgia, USA | Complete | Complete | Complete | Complete |
| New York City, USA | Complete | Complete | Complete | Complete |
| London, UK | Complete | Complete | Complete | Complete |
| Valencia, Spain | Complete | Complete | Complete | Complete |
| Lisbon, Portugal | Complete | Complete | Complete | Complete |

For every region, retain the raw PBF and derived GeoPackage separately. Record
the exact URL, source edition/date, ODbL attribution, local SHA-256, retrieval
time, conversion command, and result path. A failed conversion must preserve
the previous valid GeoPackage.

## Geographic queries

- [x] Name lookup returns local-map results with source and derived-file provenance.
- [x] User-supplied bounding-box/coordinate lookup uses an SQLite R-Tree (or
      documented equivalent) and never relies on Mac GPS.
- [x] Invalid coordinates, unknown regions, missing maps, and corrupt derived
      data fail closed without a network request.
- [x] Query tests use small local fixtures; recorded local acceptance commands
      cover every converted region.

## Travel and emergency records

- [x] Import accepts only explicit reviewed records; it does not scrape pages.
- [x] Every record has country, city, type, address, E.164 phone, official HTTPS
      source, `verified_at`, `valid_until`, and non-real-time guidance.
- [x] Status output displays source, verification age, expiry state, and the
      required refresh action.
- [x] Expired, malformed, or unverifiable records never appear as current.
- [x] Each selected region has at least one current official consular/emergency
      record or an explicit “no verified record” result.

## Final offline acceptance

- [x] Execute the CLI in a network-denied environment.
- [x] Query a named place and a bounding box in every completed region.
- [x] Query a current travel record and verify displayed provenance/age.
- [x] Query an expired fixture and verify the fail-closed response.
- [x] Run the full test suite and record commands/results in the M4 evidence.
