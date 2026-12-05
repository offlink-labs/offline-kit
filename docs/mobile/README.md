# OFFLINE-KIT mobile planning

Status: proposed, 2026-11-14. Implementation and hardware validation are pending.

The mobile PWA lets an iPhone use selected files from the attached OFFLINE-KIT SSD and optionally keep selected content on the phone. Safari and Chrome are first-class targets. Google Drive is an optional online integration.

## Reading order

1. [Product requirements](product-requirements.md)
2. [Architecture and desktop separation](architecture.md)
3. [Storage and content contract](storage-and-content.md)
4. [UX and integrations](ux-and-integrations.md)
5. [Compatibility and validation](compatibility-and-validation.md)
6. [MOB implementation milestones](implementation-plan.md)
7. [Screen concepts](mockups/README.md)

The proposed interchange format is [catalog.schema.json](../../schemas/mobile/catalog.schema.json), with a [synthetic example](../../schemas/mobile/catalog.example.json).

## Branch and scope

Planning branch: `docs/mobile-pwa-planning`, based on main commit `b6e4349b421d68e45c086d4390db20b25df0f1e3` (private v1.3.0 baseline).

Desktop source lives in `frontend/` and `src/offline_kit/`. Desktop plans live in `docs/ui/`, `docs/SPEC.md`, and `docs/IMPLEMENTATION_PLAN.md`. Mobile requirements live in this directory and use MOB identifiers. Future mobile implementation belongs in `apps/pwa/`.

Use short-lived `mob/MOB-XX-description` branches based on the merged mobile planning baseline. Target main for independently reviewable PRs. A branch started before these plans merge may branch from this planning branch and target it until the plans land. Use separate worktrees for simultaneous desktop and mobile work. Shared changes must explicitly identify both consumers and their validation.

This package adds documentation, a proposed schema, and concept images. It does not complete any MOB milestone. Repository visibility remains governed by the private-release policy. Original software uses the existing AGPL-3.0-only license. Content, fonts, models, and hardware designs have separate rights.

## Evidence limits

Direct SSD access with low temporary phone storage, app-resume behavior, encrypted APFS access, and large media seeking require MOB-01 device evidence. A browser selecting a folder does not establish a persistent mount or prove zero-copy access.

MOB-01 uses a disposable HTTPS probe, including a single-file storage experiment; production acceptance belongs to MOB-02 through MOB-05. Read the [browser prerequisites and fallbacks](compatibility-and-validation.md#browser-prerequisites-and-fallbacks) and [per-folder selection boundary](storage-and-content.md#ssd-selection-boundary) before implementation. This review update authorizes planning changes only. The [UP-00 unified product package](../product/README.md) is the follow-on planning baseline. MOB-01 supplies feasibility evidence alongside it; production mobile work follows the shared [acceptance matrix](../product/PARITY_MATRIX.md) and [integration dependencies](../product/IMPLEMENTATION_PLAN.md).

## Accepted Maps integration — 2026-11-15

The [Maps direction](../maps/README.md) is accepted, while phone implementation and device acceptance remain pending. [MAP-04](../maps/MILESTONES.md) coordinates with MOB-01/02/09. Phone-local maps use explicitly selected local packages; Pi/desktop-connected maps require a reachable host and do not imply disconnected-phone readiness. Browser storage feasibility and native fallback remain open decisions.

## Responsive desktop frontend — 2026-11-18

[RWD P1](../ui/RESPONSIVE_REVIEW.md) and the subsequent P2 detail/download flows adapt the desktop frontend to
phone/tablet viewport sizes and supply reusable interaction requirements for
future mobile work. This work does not implement the production PWA or establish phone
SSD access, LAN connectivity, phone-local inference or device acceptance.
