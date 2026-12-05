# Unified product delivery plan

Status: UP-00 adopted in merged PR #30. [UPI-01](UPI_01.md) merged in PR #31 with contract/fixture evidence. UPI-02 shared/desktop foundations are implemented for review; its mobile gate and later slices remain pending. Merging this plan adopts acceptance scope, not unrestricted execution of every slice. Follow the repository review cadence and explicit download/release authorization boundaries.

[UPI-02 foundations](UPI_02.md) now have shared/desktop implementation and paired
fixture evidence for review. Its full two-production-build gate remains open:
MOB-01 has no recorded device go decision and MOB-02 has no production consumer.
This does not waive either gate or authorize mobile implementation.

## Dependencies

UP-00 review and MOB-01 feasibility can progress together. MOB-02 requires both the approved common product baseline and a viable SSD decision. UPI-01 establishes contracts before MOB-03's exporter or UPI-03's new state models. Cross-device continuation is a separate integration slice, not an implicit side effect of catalog refresh.

| Slice | Scope and parity IDs | Dependencies | Completion evidence |
| --- | --- | --- | --- |
| UPI-01 — Shared contracts and catalog bridge | Versioned schemas/types, durable identity mapping/backup design, metadata-search semantics, provenance and capability/job adapters. UP-02–07, UP-11, UP-21. | UP-00; reconcile current merged M8 catalog/index changes | Python/TypeScript conformance on common fixtures; preserve desktop CLI/API behavior; documented migration and recovery; no mobile hardware pass inferred |
| UPI-02 — Unified frontend foundations | Semantic tokens, vocabulary, common components, responsive journey states and presentation preferences. UP-01, UP-04, UP-07, UP-14, UP-20, UP-22. | UP-00; UPI-01 capability contracts; align with MOB-02 | Both production builds; paired journey/accessibility evidence; existing desktop packaging works |
| UPI-03 — Desktop managed readers and state | Fill actual desktop gaps for common reader outcomes, positions/bookmarks, retention/clear semantics and provenance. UP-03, UP-08/09, UP-12/13, UP-16. | UPI-01; reconcile then-merged UI-memory/M8 work; align with MOB-04/05/06 | Desktop fixture/reader tests, safe revision changes, no browser persistence of sensitive state, source-preserving deletion and existing memory regression checks |
| UPI-04 — Explicit cross-device continuation | Versioned state envelope, preview/conflicts, idempotence, deletion ledger/epochs and offline import/export. UP-09/10, UP-13/14, UP-21. Preference transfer remains deferred. | UPI-01, UPI-03 and mobile managed-state implementation | Mac → phone → Mac fixture round trip; repeated/older/divergent imports; changed-edition handling; cancel/invalid/quota/restart behavior |
| UPI-05 — Paired acceptance and release evidence | Run all required Core/Adapted rows and truthful extension states. | UPI-01–04 plus relevant MOB-01–07 implementations | Exact-commit contract, journey and physical-device evidence; published support matrix and limitations; no unresolved required-row failures |

Each slice may contain small focused PRs. The implementing PR author owns the relevant frontend/service work and evidence; a shared-contract change author owns compatibility evidence for both consumers. Record concrete owner and PR links when work is started. The product reviewer approves scope changes; engineering cannot silently waive acceptance.

## Desktop and mobile coordination

Desktop stays in frontend/ and src/offline_kit/; mobile stays in apps/pwa/. Shared code extraction is allowed only in focused PRs after both consumers are examined. Shared semantic contracts can be implemented separately in Python and TypeScript with fixture conformance; backend parity does not mean running the Mac stack in a browser.

The active M8 branch is independent and not folded into UP-00. Before changing index metadata, search or UI memory, inspect its merged status and reconcile overlapping behavior. Record the exact desktop baseline used. M8 answer quality and M1 daily-use results retain their own gates; a successful parity check cannot close them.

The first vertical slice after feasibility is: export a synthetic approved library → browse/search the same metadata on both apps → inspect matching provenance → open a supported file → lose/recover source access. Then add managed state and explicit continuity against their own fixtures. Do not build two complete products before testing common contracts.

## Gates

- **UP-00 planning:** reviewed decisions, targets, responsibility, contract boundaries, acceptance scenarios and dependencies. No runtime evidence is claimed.
- **MOB-02 foundation:** approved UP-00 plus MOB-01 go decision; UPI-02 alignment is part of the foundation work.
- **MOB-03 catalog:** UPI-01 conformance and exporter mapping; new catalog fields cannot bypass desktop compatibility.
- **Unified core beta:** UPI-05 and all Core/Adapted rows pass in advertised contexts. This includes explicit supported-progress/bookmark transfer through UPI-04.
- **Publication:** separate release authorization remains required; the repository remains private.

If a hardware result invalidates a target, record the blocked row and propose a scope revision across the decision record, matrix and roadmaps. Do not hide the gap by renaming a required capability an extension. A narrower mobile preview can be explicitly scoped, but cannot claim unified core parity.

## PR checklist

Include parity IDs, contract versions, affected consumers, exact baseline commits, design/state examples, test commands/results, evidence limits, migration/rollback, source/license effects and disk/network effects. Shared changes run both consumers' conformance checks and relevant builds. Platform-specific changes run their tests plus affected shared cases. Do not mark proposed acceptance cases passed from schema-only or documentation checks.

## Accepted Maps integration — 2026-11-15

The accepted [MAP delivery track](../maps/MILESTONES.md) runs alongside UPI. MAP-01–03 deliver the desktop renderer, package lifecycle and explicit import/catalog integration. MAP-04 coordinates with MOB-01/02/09 for phone support; MAP-05 adds search; MAP-06/07 add later capabilities.

Use UPI-01 identity/capability/job contracts where compatible; review schema extensions with both consumers before relying on them. UI changes coordinate with UPI-02. Saved map-data transfer requires a separately versioned contract and is not implied by UPI-04 reading continuity. UPI-05 core acceptance neither waits on an unadvertised Maps extension nor certifies it; advertised Maps support requires its own MAP evidence.

## Proposed brand transition — BR-00

[BR-00](BRAND_TRANSITION.md) defines the separate BR-00–04 visual migration track, ownership, requirements and review gates. The initial gallery and Home/Library/item-detail designs are synthetic review artifacts, not shipped components. BR-01 begins after design approval and baseline reconciliation; coordinate shared UI with UPI-02 and active MAP work.

BR-00 direction approved on 2026-11-15; [BR-01 shared themes/components](BR_01.md) approved on 2026-11-16. [BR-02 desktop screen migration](BR_02_CONTINUATION.md) is visually approved on 2026-11-17 across all six tabs and embedded Maps controls. Focused branch validation, screen-reader acceptance and target-device acceptance remain before release. Phone adoption and BR-03 identity-art closeout remain separate scope.
