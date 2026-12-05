# MAP-02 technical acceptance — 2026-11-22

**Accepted for the tested 8 GB Apple M1 desktop workload**, explicitly authorized by the user after automated and manual evidence review. Full-detail regional styles and the 32-tile cache are retained. The official aggregate Chrome RSS gate is 1.3 GiB (1,395,864,371 bytes).

The r7 run `20261122T221236Z` passed automation: peak Chrome RSS was 1,277,050,880 bytes (1,218 MiB), peak swap growth was zero, and every sampled pressure level was normal. Hardware and before/after network snapshots identify the target M1 and disconnected interfaces. The operator confirmed continued disconnection for the run.

Manual checks passed for visible labels/attribution, independent selection of Atlanta, Portugal and Valencia, coverage transitions, and missing/corrupt Atlanta fallback. After restoring Atlanta, a registry checksum mismatch was resolved using a checksum-matching registry; full preflight passed. The operator then confirmed every restart step passed and supplied the eighth screenshot showing Atlanta detail ready offline with streets and labels. These are operator-reported interactive checks supported by screenshots, not newly automated checks.

Evidence:

- [Machine-readable technical sign-off](technical-acceptance-2026-11-22.json)
- [Completed manual review](../../../maps/map02-m1-manual-results.json)
- Automated originals: `/Volumes/OFFLINE-KIT/M1-maps-r7/MAP-02/evidence/20261122T221236Z/`
- Eight manual screenshots and registry backup: `map02-diagnostic/results/manual-20261122T221236Z/`

The automated report is preserved unchanged; its pending-review fields describe the state when automation ended. This separate sign-off closes technical acceptance for this workload. No further live M1 checks are required for this sign-off. No application code, style, cache, memory gate or sealed bundle was changed by finalization.

Redistribution, final notices and product release authorization remain separate. This record does not accept other MAP milestones, phone support, geographic search, or production coverage definitions. Earlier pending technical-acceptance statements are historical and superseded for this tested scope only.
