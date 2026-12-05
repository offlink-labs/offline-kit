# Unified frontend behavior

Status: proposed UP-00 specification. See [the matrix](PARITY_MATRIX.md) for scope and [the shared contracts](SHARED_CONTRACTS.md) for service-state meaning.

[UPI-02](UPI_02.md) records the paired state design, implemented shared/desktop
foundations and fixture validation. [Shared component documentation](../../packages/ui/README.md)
defines the executable tokens, vocabulary, preferences and accessibility behavior.
Production mobile consumption remains a MOB-02 gate.

## Common journeys and platform variants

| Journey | Shared outcome | Desktop variant | Mobile variant |
| --- | --- | --- | --- |
| Find content | Search/browse by common type/source semantics; understand available actions | Sidebar and richer search modes | Bottom tabs and metadata mode initially |
| Inspect an item | Same title, edition, source, rights, dates and warnings | SSD path and native app capabilities | Selected root/phone location and browser/share capabilities |
| Read and resume | Open supported content; retain a managed position when supported | Built-in reader or explicitly labeled native handoff | Built-in reader or external share/export |
| Continue elsewhere | Explicitly transfer supported positions/bookmarks and review conflicts | Export/import through local service and user-chosen files | User-selected import/export file; no assumed SSD write authority |
| Acquire or retain content | Understand source, destination, bytes and verification | Download to SSD | Save selected content to phone; optional online provider import |
| Recover | Keep context and explain the missing prerequisite | Start service, reconnect SSD or configure reader | Reselect folder, reconnect source or open a ready phone copy |
| Remove data | Know exactly which content/activity is owned and affected | Source-preserving memory cleanup | Device-copy removal separate from activity/bookmark cleanup |

The desktop's Home/Chat/Search/Library/Download/Settings and mobile's Library/Search/Saved/Settings may remain. Navigation differs; action meanings do not. Saved is not renamed Download: copying selected SSD content to the phone is a different destination and operation from desktop content acquisition.

## Vocabulary and state presentation

- Use Ready offline only for a supported action with verified prerequisites. Pair it with location labels such as On SSD or On iPhone.
- Use Select SSD folder for lost browser authority, App needed for a missing native reader, Unsupported format for absent reader support, and Online required for an explicit online operation.
- Publication/source-review unknown states and Publisher authentication not established remain visible in details. Do not collapse freshness, integrity and authenticity into one Verified badge.
- Continue means managed-position continuation. If only a recent-item reference is known, use Recently opened. Native readers without a callback must not imply position transfer.
- Remove device copy, Clear activity, Delete bookmark, Delete memory and Reset preferences have separate affected-data previews. Memory actions never delete source bytes or saved content copies.

Both apps need loading, empty, no-results, unsupported, permission-required, unavailable-source, incompatible-contract, quota, integrity-failure, cancelled-operation and conflict states. Errors remain visible with a next action; preserve query, filters and current item during recovery. Unknown errors are shown without silently changing search mode or contacting a remote service.

## Shared design system

Reconcile [desktop tokens](../ui/VISUAL_DESIGN_SYSTEM.md) and [mobile concept overrides](../mobile/ux-and-integrations.md) into semantic roles: canvas, surface, primary/muted text, accent, border, focus, warning and destructive action. Preserve Poppins headings, Lexend interface/body and JetBrains Mono code with bundled licensed assets. Platform variations use explicit component/context variants, not different meanings for the same token name.

UPI-02 owns a focused shared-token/component extraction only where both consumers need the same behavior. Candidate components: item/provenance details, readiness/capability badges, content cards, filters, error panels, operation progress and confirmation dialogs. Shells, file pickers, reader controls and app integrations remain adapters where needed. Existing frontend build/release packaging must remain valid; do not assume a new monorepo build is required.

All common components expose accessible names and states, visible focus, text scaling and reduced motion. Mobile uses at least 44 px touch targets and safe-area handling. Wide/narrow desktop, phone portrait/landscape, dark/high-contrast variants where supported, and large text need journey checks. Screenshot similarity is not a substitute for keyboard/screen-reader usability.

## Reader and continuity states

Common format targets are in D-01. Each implemented reader declares its exact supported subset and limits. Do not infer PDF/media support from native handoff support. Users can distinguish Open here from Open in another app.

On content revision change, explain that the previous locator refers to another revision and offer a safe restart or reviewed reconciliation. Transfer preview lists incoming positions/bookmarks, unknown libraries/editions, conflicts and deletion effects. Do not automatically choose the furthest position or most recent device timestamp. Cancel leaves local state unchanged. Re-importing the same operation shows no new change.

Retention settings explain that automatic positions/recents expire while explicit bookmarks persist until deletion. Auto-save off prevents new automatic activity writes without deleting existing history. Explicit bookmark actions still write the record the user requested. Exported transfer files are independent sensitive artifacts; clearing local memory cannot recall them from another device.

## Review deliverables

Before implementing shared components, show the paired desktop/mobile states for browse/search, details/provenance, supported-reader resume, missing-source recovery, transfer cancellation, deletion preview and state-transfer conflict. Link each design to parity IDs and service-state fixtures. Concept artwork from PR #28 is illustrative; unsupported readers, fabricated storage values or placeholder artwork must not become capability claims.

## Accepted Maps integration — 2026-11-15

Initial entry is Library/Browse → Maps and the desktop Home map action, using platform navigation already available. A map view retains package provenance and visible attribution; region detail uses a desktop side panel or phone bottom sheet. Downloads show destination and storage cost. **Scan map imports** is an explicit desktop action. Phone users explicitly select copies; map availability identifies local versus host-connected mode.

Installed tiles do not imply installed address search or directions. Show missing-detail, missing-index, lost-host and eviction states truthfully. See [accepted Maps design](../maps/MAP_DESIGN.md); these are target interactions pending MAP evidence.

## Approved brand direction

BR-00 adopts the OFFLINK neutral/yellow visual direction with Poppins/Lexend and the app-specific JetBrains Mono stack. [BR-01](BR_01.md) provides opt-in semantic themes and component states. Preserve existing capability vocabulary, platform boundaries and preference schema. Desktop screen adoption is visually accepted under [BR-02](BR_02_CONTINUATION.md); phone adoption remains separately gated.

## Responsive frontend amendment — 2026-11-18

The [RWD review and contract](../ui/RESPONSIVE_REVIEW.md) defines the accepted
phone/tablet layout changes. RWD-01/02/03 cover responsive navigation, persistent
connection information and compact Chat. RWD-04/05 implement compact detail and
download flows with state-preserving Back navigation. Desktop fixture evidence does not close mobile production or
physical-device gates.
