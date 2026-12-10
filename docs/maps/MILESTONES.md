# MAP milestones, gates and acceptance criteria

## December 9, 2026 · Custom areas preview

Implemented [custom PMTiles downloads](CUSTOM_AREAS.md) alongside the four ready-made areas. Lisbon, Tokyo and Nairobi passed download, installation, cold reopening and zoom with external traffic blocked on a 24 GB Apple silicon Mac. Distribution is a desktop prerelease. Separate 8 GB M1 measurements, independent review and a production source hosting plan remain open. Earlier milestones below record their original scope.

**2026-11-22 update:** MAP-02 technical acceptance is complete for the tested r7 full-detail 8 GB M1 workload with a 32-tile cache and 1.3 GiB RSS gate. [Sign-off and evidence](../evidence/maps/map02/TECHNICAL_ACCEPTANCE.md). Redistribution and product release approval remain separate; older pending technical-status statements below are historical for this scope.

**Status:** Accepted roadmap. Progress percentages below are rough planning estimates based on implementation and acceptance evidence; they are not official completion metrics. MAP-01 has implementation and development-host evidence but awaits its target-M1 gate. MAP-02 has a hardened lifecycle prototype, verified candidate extracts, regional HTTP Range support, and visible Atlanta, Valencia and Portugal candidate renders in desktop Chrome; Atlanta also renders in iOS Simulator Safari. The user-selected coverage definitions have documented bounding-box containment evidence; the extracts remain rectangular and must disclose their context bounds. A disposable browser check confirmed worldwide overview fallback for missing/corrupt Atlanta detail and successful detail rendering after restoring the exact archive. Counsel's preliminary guidance is to keep PMTiles and free public downloads, and treat the archives as likely ODbL Derivative Databases until a final hash-specific decision; this is not clearance to publish. Cloudflare R2 bucket `offlinklabs-map-packages` is configured with active custom domain `maps.offlinklabs.com`, but is empty. MAP-02 still awaits final written clearance, complete source/component notices, network-isolated acceptance, seam review, full recovery acceptance and target-device performance review. The iOS Simulator works; the attempted conditioners RocketSim and Faraday fail to launch on this Mac, so no offline profile has been applied ([MAP-02 evidence](../evidence/maps/map02/README.md)). No MAP milestone is complete. Existing M0–M8, M4, MOB and unified-product milestones retain their historic/current acceptance evidence.

| ID | Priority | Outcome | Estimated completion | Acceptance gate |
| --- | --- | --- | ---: | --- |
| MAP-01 | P0 | Local worldwide Protomaps/MapLibre viewer | ~75% | **Implemented; target M1 gate pending.** Pinned global PMTiles and all style dependencies render on supported Mac with network disabled; measure size, start/zoom performance, RAM and attribution; no hidden requests. |
| MAP-02 | P0 | Region package manager | ~80% | **Lifecycle and candidate-data prototype; acceptance pending.** Preview bounds/zoom/storage/license; consent, checksum verification, atomic install/update/remove, errors/recovery and global fallback. The selected coverage definitions have documented extent containment; packages remain rectangular with disclosed context bounds. Atlanta, Valencia and Portugal candidates visibly rendered in desktop Chrome from a disposable local catalog; Atlanta also rendered in iOS Simulator Safari. A disposable Chrome check confirmed missing/corrupt Atlanta detail falls back to the ready worldwide overview and restored detail renders again. Counsel preliminarily recommends keeping PMTiles/free public downloads and treating archives as likely ODbL Derivative Databases pending final hash-specific approval; no release clearance yet. Cloudflare R2 bucket and `maps.offlinklabs.com` are active but empty. Complete source/component notices, counsel decision, network-isolated rendering, seams, full recovery acceptance and target-device evidence remain. |
| MAP-03 | P0 | SSD integration | Technical accepted; release blocked | **Tested r7 M1 desktop scope technically accepted (2026-11-22).** Offline initial/post-remount workloads and supplementary read-only live recovery reconciled; see [scope and instrumentation limits](../evidence/maps/map03/TECHNICAL_ACCEPTANCE.md). Exact-hash license/provenance clearance and release authorization remain open. |
| MAP-04 | P1 | iPhone offline map support | 0% | Actual Safari + Chrome device testing; opt-in local regional data, lifecycle/restart/offline checks; native fallback decision if unreliable; no unproven direct SSD access. |
| MAP-05 | P1 | Geographic search | ~30% | **Desktop gazetteer slice implemented; acceptance pending.** Verified local country/city index, bounded search API and Maps UI are recorded in [MAP_05.md](MAP_05.md). Separately installed regional address/POI indexes, lifecycle and target-M1 accuracy/performance/offline evidence remain. Phone-local search needs separate MAP-04 device evidence. |
| MAP-06 | P2 | GPS and offline routing | 0% | Permission-based location, region graph and local route engine, pedestrian/driving profiles if validated, honest absence/staleness states and measured resource use. |
| MAP-07 | P2 | Terrain and geographic knowledge | 0% | Optional overlays, GPX/KML import and saved pins, locally linked Kiwix; licenses and safety warnings verified. |

## First demonstrator

Using **Atlanta metro, Valencia region and Portugal** as controlled test packages, prove independent install/remove and seamless transition from global overview to available detail. These are test targets, **not** established pack sizes. Log exact dataset snapshot, download/build recipe, extent, bytes, hashes, style dependencies, runtime memory, network trace and screenshot evidence.

## Implementation and migration go/no-go

After MAP-01/02, review code/UX reuse, world-overview storage, actual region sizes, licensing, desktop performance, tile seams, and migration costs. After MAP-04, decide whether a browser-only phone architecture is supportable. Do not mark current M4 replaced, change primary navigation, or declare new production behavior until these decisions are signed off and tests pass.

## Do-not-regress checklist

Existing M4 GeoPackage/CLI queries and source/attribution records; desktop local chat, catalog and downloads; PWA planning contracts; offline-without-network baseline; no data loss in personal files or pins.

## Sequencing and measurable acceptance

The product direction is accepted; these gates decide implementation readiness and migration. MAP-01 proves the local renderer and assets first. MAP-02 depends on that proof and establishes package/schema/lifecycle contracts. MAP-03 integrates imports and catalog behavior using those contracts. MAP-04 phone experiments may start early, but production phone support depends on validated package contracts, relevant MOB-01 findings and the mobile foundation. MAP-05 desktop search can proceed in parallel with MAP-04 using the MAP-02/03 package and verification contracts; it does not require phone support. Record any provisional index contract and reconcile it with accepted package contracts before MAP-05 acceptance. Phone-local search requires separate MAP-04 device/lifecycle evidence and is not implied by desktop acceptance. GPS and routing belong to MAP-06 (P2); terrain and saved geographic annotations belong to MAP-07 (P2). Shared contract changes follow UPI compatibility requirements.

Before each performance experiment, record numeric pass/fail budgets for startup, tile-seek latency, peak memory and storage on the target device, plus the measurement method. Thresholds are not yet selected. A report containing measurements alone cannot close the gate. Preserve all results, including failures, with source versions, network traces and actual-device versus fixture labels. No MAP milestone can be marked complete from documentation checks.

## MAP-01 implementation review

The [offline desktop overview](MAP_01.md) is implemented for review with development-M5 evidence. Target 8 GB M1 acceptance remains pending; MAP-01 is not yet marked complete. MAP-02's lifecycle, candidate data, current blockers and test evidence are documented in [MAP-02 evidence](../evidence/maps/map02/README.md). MAP-03's consented import lifecycle and mounted-volume checks are implemented, while target-device/remount, offline/performance and provenance acceptance remain. MAP-04 through MAP-07 remain future work.

## MAP-03 parallel slice

The import scanner, consented installer, registry integration, viewer range
serving and removal are implemented against the fixed
`maps/imports/<id>/<edition>/` contract in [DATA_PACKAGES.md](DATA_PACKAGES.md).
Synthetic failure-path tests and a real PMTiles lifecycle run on the mounted
volume pass. Target-M1 initial/post-remount workloads and supplementary read-only live recovery are technically accepted for the tested r7 scope; the recovery instrumentation limits are explicit. Source-package license/provenance and release clearance remain open. See [MAP-03 technical acceptance](../evidence/maps/map03/TECHNICAL_ACCEPTANCE.md).

### MAP-05 responsive integration

Lisbon regional search v4 is integrated with the responsive frontend. Preserve
synthetic Atlanta fixture evidence separately from Lisbon edition/accuracy
evidence. See MAP_05.md and the responsive integration record; M1 and physical
phone acceptance remain open.

The integrated MAP-05 follow-up also prefers London, UK and Sydney, Australia
for unqualified global city searches; qualified-name alternatives remain
available. See the v4 accuracy fixture and city-ranking evaluation.

Latest MAP-05 ranking update:
| MAP-05 | P1 | Geographic search | ~60% | **Lisbon v4 development evaluation passed.** The global gazetteer and the verified regional edition passed 49/49 queries on the M5, including 20 first-result checks. Seixal city ranks first and Rossio selects Praça Dom Pedro IV by alias. Keyboard selection distinguished both Seixal results across restart. Missing and corrupt v4 copies fell back to v2 and recovered through a reviewed update. Independent [fixture sign-off](../evidence/maps/map05/fixture-v4-review.md) and VoiceOver review, target 8 GB M1 performance, disconnected/DNS evidence and physical remount remain open. Phone-local search depends on MAP-04. [Results and target instructions](MAP_05.md) |
