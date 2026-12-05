# UPI-02 — unified frontend foundations

Status: shared/desktop foundation slice implemented for review; full UPI-02
acceptance remains pending the MOB-02 production consumer. This slice follows
merged PR #31 at `613b92b8148074694f80847fc5f710db4f79afd6`, including the
then-merged M8 implementation. The existing approved desktop layout remains the
starting point; this change preserves the merged backend without adding M8 work.

## Paired state design, before extraction

| Journey / parity IDs | Desktop presentation | Mobile presentation | Shared evidence / boundary |
| --- | --- | --- | --- |
| Browse/search: UP-01/04 | Sidebar, existing FTS query/filter semantics | Narrow cards and independent filters | Same semantic tokens, named controls and state panels; metadata fixtures from UPI-01. No replacement of desktop FTS. |
| Details/provenance: UP-07 | Local path, known source and edition, app actions | Selected-root path and verified copy/source actions | Publication, source review, integrity and publisher authentication remain distinct. Unknown values stay explicit. |
| Reader resume: UP-01/22 | Text preview or labeled native handoff; Recently opened when no managed locator | Illustrative supported-reader resume state only | No functioning resume control until UPI-03/MOB-04. A recently opened item is not a transferable position. |
| Missing source: UP-07 | Reconnect SSD or retry local service | Select SSD folder; retain a verified phone copy if available | UPI-01 capability fixture drives label/recovery. Retry retains query/filter/item context. |
| Transfer cancellation: UP-07 | Download to SSD; byte count only when known | Save to phone; verify before ready | Shared operation presentation, typed recovery and cancellation callback; fixture cancellation is not a storage implementation. |
| Deletion preview: UP-14 | Explicit affected-data list for Delete memory | Separate Remove device copy preview | Accessible confirmation defaults to Cancel. Source files never follow memory cleanup. Existing desktop deletion API semantics stay intact. |
| State-transfer conflict: UP-22 | Review conflicting revisions | Same conflict explanation and explicit review | Presentation fixture only; UPI-04 owns transfer and conflict resolution. No fabricated successful import. |

The review build renders paired widths and synthetic states using the same
components as desktop. It is not the production PWA. MOB-01 has no recorded go
decision and apps/pwa does not yet exist; MOB-02 production build/install/offline
launch and device acceptance remain gated. UPI-02's full two-production-build
gate cannot be claimed from a fixture build.

## Implementation boundary

Shared code lives in packages/ui; desktop adapters stay in frontend. Presentation
preferences are versioned, bounded and contain only theme/contrast, text size and
motion choice. Queries, content, paths, account information and backend settings
never enter that browser storage record. Clearing presentation preferences is
separate from deleting memory or resetting runtime configuration.

Validation uses a disposable source copy and fake SSD fixtures. No physical SSD
mutation, package installation, content acquisition or mobile service worker is
part of this slice.

## Delivered foundations

- [Shared UI package](../../packages/ui/README.md): semantic light/dark/contrast
  palettes, explicit vocabulary, readiness, provenance, state/error panels,
  operation progress, accessible confirmation and presentation controls.
- Desktop CSS now consumes semantic roles instead of divergent hardcoded
  colors. Rem-based type allows the appearance text-size control to scale all
  six screens. Existing fonts, navigation and approved parchment layout remain.
- Settings offers Appearance independently of service availability. Delete
  memory previews its actual existing backend deletion scope, initially focuses
  Cancel, supports keyboard cycling/Escape, restores focus and displays request
  errors inside the modal. No API or retention-policy migration is introduced.
- Catalog details distinguish unknown publication/review/authentication from
  local integrity. Existing API fields remain authoritative; missing publication
  or publisher evidence is not fabricated. Search retry keeps query, filters,
  selected detail and preview; retained readiness stays marked for rechecking
  until a fresh detail request succeeds. Changing the query/filter scope clears
  the old detail intentionally. Index operation counts remain records, never bytes.
- A separate `frontend/review.html` / `review-dist` build presents the paired
  synthetic journeys. Desktop `dist` and its archive exclude that review entry
  and fixture interface. The paired view uses UPI-01 metadata search; desktop
  keeps its existing full-text search. Neither gains hidden network fallback.

Requirements: UP-01, UP-04, UP-07, UP-14, UP-20 and UP-22 foundations; related
[SPEC stories](../SPEC.md#3-user-stories) U05, U06, U12, U13 and U14. No whole
cross-platform parity row is marked passed. Components are extracted only where
desktop and paired fixture behavior is shared; platform shells, file grants,
reader controls, copying and provider integrations are left to their adapters.

## Validation and review

[Evidence](evidence/upi02/README.md) records commands, runtime versions, tests,
screenshots and known limits. Local checks include shared UI semantics/contrast,
the existing Python/TypeScript conformance cases, TypeScript and both desktop
and fixture builds, the full Python suite, the existing desktop browser
regressions, and packaged bundle/release checks. CI builds the fixture entry
separately and checks shared UI semantics using existing locked dependencies.

The advisory review's workflow checksum is refreshed after inspecting the two
added direct-compiler/fixture-build commands. They use the locked TypeScript and
Vite entry points; no npm invocation, workspace, hook, package manifest, lockfile,
Node pin or npm bootstrap changes. The original npm command reachability evidence,
two tool advisory classifications and review expiry remain unchanged. The binding
regression test and an explicit online audit pass; no advisory waiver is added.

Browser checks cover populated screens at 320–1440 px, up to 200% text size,
three palettes, forced colors/reduced motion, cancellation/focus return,
deletion request failure, retained search detail after 503, denied storage and
allowlisted preference persistence. External browser requests are blocked and
recorded. These are Chromium fixture checks, not VoiceOver, Safari/Android,
real file selection or physically disconnected mobile acceptance.

## Migration, rollback and remaining gates

Presentation storage is an additive versioned record. Older clients ignore it;
unknown versions load defaults. Reset appearance does not reset backend settings
or delete memory/content. Rollback restores the previous desktop bundle and
can leave the harmless presentation record in place. There is no database,
content, identity or runtime configuration migration.

No dependencies, fonts, artwork or content were downloaded/installed. The
already-licensed Unicode notice is copied into static assets for the review
consumer that bundles UPI-01 normalization data. License-copy drift is tested.
Test servers bound to loopback and operated only on disposable fake SSDs. The
physical SSD, its runtime and original content were not modified.

Next acceptance gates are MOB-01's recorded device go decision, MOB-02's real
production PWA consumer, then paired production accessibility/device evidence.
Do not treat the review build as satisfying those gates or start UPI-03/MOB work
without the next authorized slice. Review this foundation change first.
