# MAP-03 technical acceptance — 2026-11-22

**Technically accepted for the tested r7 desktop SSD-integration workload on Apple M1 with 8 GiB RAM**, explicitly authorized by the user. License approval and release authorization remain blocked and separate. Dates here use America/New_York; original evidence identifiers retain UTC timestamps.

## Scope and measured results

The candidate is `portugal-area-candidate`, edition `2026-11-16-z11`, 43,270,835 bytes, SHA-256 `bef8d959842e068ee092b12753ebd5f234290b0f43b1486aed629320a9c5d6b9`. The app checkout is `/Volumes/OFFLINE-KIT/M1-maps-r7/checkout`. This sign-off covers scan, consented install, verified registry/range serving, browser rendering/retry/keyboard pan, removal with source preservation, repeat checks after physical remount, offline Catalog/Chat, and the supplementary read-only live recovery observation.

| Check | Initial phase | Successful post-remount phase |
|---|---:|---:|
| Peak aggregate browser RSS | 881.28125 MiB | 862.59375 MiB |
| Official MAP-03 gate | 1024 MiB | 1024 MiB |
| Swap change | −8 MiB | 0 MiB |
| Sampled memory-pressure level | 1 (normal) | 1 (normal) |
| External browser requests | 0 | 0 |
| Warm range p95 | 2.241 ms | 2.445 ms |
| Automated workload / manual Catalog and Chat | Passed / passed | Passed / passed |

Both workload reports pass their predeclared rendering, latency, storage, browser-memory and swap budgets. The original imports were preserved after managed removal. Physical absence was observed by the Mac-hosted guide, and the remounted APFS volume UUID matched `095FC9A3-FC49-4CE2-BE79-5CAB8247AA37`.

MAP-03's gate remains **1 GiB (1,073,741,824 bytes)**. MAP-02's independent gate remains **1.3 GiB (1,395,864,371 bytes)**, with full-detail style and the 32-tile cache unchanged.

## Evidence reconciliation

- Initial phase and successful post-remount workload: `/Volumes/OFFLINE-KIT/M1-maps-r7/checkout/docs/evidence/maps/map03/m1/20261123T011201Z-a6857f39/evaluation.json`.
- Successful resume artifacts: `resume-20261123T015225Z-21230704` within that report directory.
- Later live recovery: `map03-diagnostic/live-recovery-results/20261123T022802Z-6ee3bac2/result.json`.
- [Machine-readable technical sign-off and original evidence hashes](technical-acceptance-2026-11-22.json).

The later recovery run observed initial rendering, physical SSD absence, Maps unavailable/reconnect guidance, and rendering after reconnection of the same UUID. Automated status changed from ready to unavailable and back to ready in the **same server process; no restart was required**. Before/after network checks showed Wi-Fi off, no active external interfaces, and no default IPv4/IPv6 routes. The operator confirmed the corresponding visible states.

The original combined evaluation remains `passed: false`, `phase_status: incomplete`, with its earlier live-recovery observation false and license review missing. Those fields truthfully describe that evaluation. This separate reconciliation uses the later recovery evidence to close the scoped technical observation, without rewriting the original or implying license approval. Earlier failures, corrected manual answers, and archived pre-resume evaluations remain preserved.

## Recovery test limitations

The live server used 137 unchanged r7 app/config/static files and a Python runtime staged on the Mac so the SSD could be safely ejected. Their recorded hashes were checked against the r7 checkout. Application data stayed on the SSD. The helper allowed only GET/HEAD and used a Python filesystem write guard; no blocked write attempts were recorded. Local runtime/evidence files were intentional harness writes. This is **not a whole-system filesystem audit or proof of an uninstrumented mutating workflow surviving removal**. These limits are part of the accepted technical scope, not waived or hidden requirements. Browser visual checks remain operator observations.

## Separate release blockers

No written human redistribution approval exists for this exact candidate hash and intended distribution scope. Exact-build provenance, notices/access terms clearance and release authorization remain separate. This technical acceptance does not approve package distribution, other MAP milestones, phone support, broader model answer quality, or untested geographic coverage. No further test rerun is required to finalize this scoped technical record.
