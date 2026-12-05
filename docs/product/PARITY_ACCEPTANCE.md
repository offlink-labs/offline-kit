# Paired acceptance scenarios

Status: specified, **not run** against a mobile implementation. These are acceptance procedures and expected outcomes, not passing results. See [matrix scope](PARITY_MATRIX.md), [contract semantics](SHARED_CONTRACTS.md) and [delivery ownership](IMPLEMENTATION_PLAN.md).

## Fixtures and execution

The [synthetic fixture pack](fixtures/README.md) supplies two independently identified roots, duplicate filenames/titles, Unicode search data, content hashes and expected common-metadata query results. It is safe to copy into a temporary fake SSD. Its expected results are an oracle for future adapters, not proof an adapter exists.

UPI-01 adds malformed/oversize catalogs, old/future contract versions, bad references, changed revisions and adversarial paths as generated fixtures. UPI-03/MOB-04 adds bounded licensed or synthetic PDF/image/audio/video fixtures with exact MIME/codec/size/hash records. MOB-01 uses separately authorized representative device data for staging/memory measurements; tiny text fixtures cannot establish hardware feasibility.

Run contract cases through both Python and TypeScript adapters. Then run the common user journeys on production builds with internet disconnected, keeping the desktop loopback service available where required. Exercise source loss separately from internet loss. Finally repeat device-dependent cases on the M1 and exact iPhone Safari, Chrome and Home Screen contexts. A desktop browser simulation cannot satisfy USB, encrypted-volume, OS staging, eviction or suspension evidence.

## Scenario matrix

Every AC-UP-XX maps to UP-XX. Core/Adapted rows require both advertised implementations to pass; extension rows require honest unsupported states everywhere and full functional evidence only where advertised.

| Case | Setup and action | Required observable result |
| --- | --- | --- |
| AC-UP-01 | Render common library/details/loading/error fixtures in desktop wide/narrow and mobile portrait/landscape. | Semantic tokens, categories and action meanings agree; navigation is usable with touch/keyboard and no misleading placeholder capability. |
| AC-UP-02 | Export both roots, rebuild desktop index, re-export/rebind; introduce duplicate basenames, changed bytes and an ambiguous move. | Logical IDs remain stable across reindex; roots do not collide; changed content has a new revision; ambiguous moves require explicit reconciliation. |
| AC-UP-03 | Display registered and personal fixtures with complete/missing/old dates, licenses and publisher evidence. | Both apps preserve known provenance and explicit unknown/stale states; a locally matching hash never implies a current or publisher-authenticated source. |
| AC-UP-04 | Aggregate both roots and filter by category/source; include a pack and an invalid cross-root reference. | Correct membership without ID collisions; invalid references are rejected; optional device categories do not appear as working capabilities. |
| AC-UP-05 | Run every fixture query/filter through explicit metadata mode; paginate identical titles and refresh mid-page. | Expected ordered identities match on both adapters; no implicit accent stripping; snapshot refresh requires restart rather than duplicate/missing records. |
| AC-UP-06 | Offer full-text/semantic modes only on capable configurations; run metadata mode offline on both. | Unsupported modes explain the limitation; metadata matches are not labeled full-text and local queries never automatically leave the device. |
| AC-UP-07 | Combine known catalog with lost file authority, readable unsupported media, missing reader, and verified phone copy. | Location, access, integrity and reader support are distinct; only executable offline actions are Ready offline; each blocked action has its correct recovery route. |
| AC-UP-08 | Open each D-01 target fixture, then unsupported/oversize/malformed variants. | Advertised formats work offline within recorded limits; failures preserve UI state and do not crash or claim unsupported codecs. Built-in and native support are distinguishable. |
| AC-UP-09 | Save a managed text/PDF/media position, restart, reopen; repeat after content revision changes and through a native app without callbacks. | Supported locator is restored accurately; old-revision position is reconciled safely; native recent activity is not mislabeled managed resume. |
| AC-UP-10 | Mac export → phone preview/import → edit → Mac return; repeat same package and import divergent/old packages. | Offline continuation works; repeats are idempotent; unknown editions/libraries remain unresolved; conflicts/deletions require the specified preview; cancel changes nothing. |
| AC-UP-11 | Start copy/download, cancel, exhaust quota, corrupt bytes and restart at each stage. | Total/destination/consent are clear; temporary data has bounded cleanup/retry; completion requires verification; originals and known-good destinations survive. |
| AC-UP-12 | Remove a copy shared by two packs or pinned individually; clear activity and retry interrupted deletion. | Only owned/unretained data is removed; shared retention and reported reclaimable bytes are correct; source hashes stay unchanged. |
| AC-UP-13 | Test default retention, lower it with confirmation, disable auto-save, create an explicit bookmark, clear activity and Delete memory. | Positions/recents expire at the documented boundary; no new automatic state when disabled; bookmarks follow explicit policy; source/copy bytes and preferences survive memory deletion. |
| AC-UP-14 | Apply common presentation keys, reset preferences, and present unknown future keys. | Same setting meanings/defaults; safe unknown-key handling; reset preserves memory/content; device-specific settings never enter transfer envelopes. |
| AC-UP-15 | Disable internet, run common journeys, then independently disconnect SSD, stop desktop service, lose browser authority or evict phone data. | No baseline external requests; readiness identifies the failed dependency accurately; preserved known metadata never masquerades as readable bytes. |
| AC-UP-16 | Open/edit/export a document via a supported external app, including cancellation and offline use. | Receiving app, copy semantics, export destination and revised content are explicit; refreshed catalog binds the right revision; no arbitrary command execution. |
| AC-UP-17 | Exercise supported Drive flow, revoke login, disconnect network, and retry interrupted upload. | Local tasks continue account-free; online actions are labeled; no duplicate retry or credentials in export/logs; unsupported desktop feature remains unavailable. |
| AC-UP-18 | Show AI capability/readiness on supported/unsupported configurations; run quality fixtures only where inference is advertised. | No hosted fallback or false equivalence claim; quality, citation and performance evidence are separate. M8/MOB-10 gates remain independently recorded. |
| AC-UP-19 | Open/search/remove each advertised EPUB/ZIM/map fixture, including unsupported-device cases. | Per-format capability/storage/offline evidence exists before advertising; metadata-only access is labeled; source provenance and copies remain correctly owned. |
| AC-UP-20 | Perform common journeys with keyboard/screen reader, large text, contrast and reduced motion; rotate phone. | Focus/labels/progress/errors remain usable; touch targets and safe areas work; no clipped required controls or color-only status. |
| AC-UP-21 | Read supported prior versions, reject future majors, interrupt migration/import/deletion, and replay an old transfer after deletion-ledger compaction. | Atomic/recoverable state; source preservation; incompatible epochs/versions fail with guidance rather than resurrecting cleared data or losing saved state. |
| AC-UP-22 | Inspect mobile system-operation affordances and run existing desktop CLI compatibility checks. | Mobile does not pretend to install Mac tools or execute SSD code; desktop commands preserve their established behavior. |

For invalid input cases assert bounded parsing/allocation and no source writes. For failed/cancelled state mutation assert the stored before/after state, not just an error toast. For source preservation compare actual fixture hashes. For no-network claims capture requests and distinguish expected desktop loopback traffic from external requests.

## Evidence record

Each record contains:

```text
case_id / parity_id:
result: not_run | pass | fail | blocked
evidence_kind: contract | browser_journey | physical_device
desktop_commit / mobile_commit / contract_version:
fixture_paths_and_sha256:
device / OS / browser_version / installed_or_tab:
drive_filesystem_encryption / cable_hub / free_storage:
steps_and_preconditions:
expected / observed:
elapsed_time / storage_before_peak_after / limits:
network_capture / source_hash_comparison:
recovery_result:
evidence_artifacts:
responsible_owner / linked_PR:
limitations_or_blocker:
```

Use not-applicable for fields genuinely irrelevant to a contract test, with a reason. Synthetic/automation results never inherit a physical-device pass. Record fixture/contract versions and both exact app commits for cross-platform evidence; screenshots alone are insufficient. Redact private filenames and use licensed/synthetic fixtures in published artifacts.

## Enforcing acceptance

UPI-01 implements executable fixture conformance in both languages and enables mandatory schema format checks. Future shared-contract PRs run those checks plus both builds. Implementing PRs cite AC-UP cases and attach results; undocumented assumptions or unrelated test counts do not close a row.

UPI-05 reconciles the complete result set against the matrix at release. Every required Core/Adapted case must pass on each advertised context, with hardware-specific checks performed on hardware. Extensions need independent evidence where advertised and honest unavailable states elsewhere. A failing required row blocks a unified-core claim until fixed or explicitly re-scoped in the decisions, matrix and roadmaps.
