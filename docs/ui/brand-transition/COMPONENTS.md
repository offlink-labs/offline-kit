# BR-00 component and state contracts

Proposed; see [transition spec](../../product/BRAND_TRANSITION.md). The standalone gallery demonstrates visual direction, not production React APIs. All content and actions are synthetic.

| Component | Variants / states | Behavior and semantic requirements | Planned owner |
| --- | --- | --- | --- |
| Button | Primary, secondary, quiet, destructive; default, hover, focus, pressed, disabled, busy | Native button; Enter/Space; focus outline; busy announced and duplicate action blocked; disabled reason nearby when needed | packages/ui |
| SearchField | Empty, populated, focus, no results, unavailable | Visible label; Enter submits local query; retained query on recovery; clear must be named; never implicit web fallback | packages/ui + screen adapter |
| FilterChip | Selected, unselected, focus, disabled | Native button with aria-pressed; label remains visible; selected fill with dark text | packages/ui |
| ContentCard | Ready, app needed, unavailable source | Named detail action; location separate from action readiness; no nested button; no fabricated resume position | packages/ui |
| Badge / CapabilityStatus | Ready offline, App needed, Source unavailable, Online required | Words plus semantic color; consume validated state; no readiness inferred from location alone | Existing packages/ui |
| StatePanel | Loading, empty, no results, cancelled, unsupported, permission required, source/service unavailable, quota, integrity failure, incompatible contract, conflict | Heading/detail/next action; loading/empty informational status, errors alert; preserve context | Existing packages/ui |
| OperationProgress | Determinate, indeterminate, cancelled, failed | Native named progress; display measured bytes only; cancel/retry belongs to operation adapter | Existing packages/ui |
| ProvenanceDetails | Known, unknown, unauthenticated | Source, license, edition, dates, integrity, authentication distinct; never collapse to Verified | Existing packages/ui |
| Confirmation | Idle, busy, failed | Native dialog; Cancel initial focus; focus trapped/restored; Escape only when idle; affected data listed; no deletion in component | Existing packages/ui |
| Navigation | Current, idle, focus; wide/narrow | aria-current; narrow wraps into labeled rows in review; production menu behavior retained until approved | frontend shell |
| Appearance | Light, dark, contrast; 100/125/150/200% text; system/reduced motion | Existing persisted preferences remain authoritative in production; review controls use session-only values | Existing packages/ui |

## Theme roles

Keep `--ui-*` naming in production. Review uses short local names for isolated markup; it is not a second distributable design system.

| Review role | Intended production role | Meaning |
| --- | --- | --- |
| --canvas / --surface / --subtle | --ui-canvas / --ui-surface / --ui-subtle | Page, card, secondary fill |
| --text / --muted | --ui-text / --ui-muted | Foreground roles |
| --yellow / --on-yellow | --ui-accent-fill / --ui-on-accent | Selective yellow fill and dark foreground |
| --action | --ui-action-text | Text actions, not yellow in light theme |
| --line / --control | --ui-border / --ui-control-border | Decorative divider vs meaningful boundary |
| --focus | --ui-focus | Focus outline independent of accent |
| --good / --good-bg | --ui-success / --ui-success-surface | Ready capability |
| --warn / --warn-bg | --ui-warning / --ui-warning-surface | Attention and prerequisites |
| --danger / --danger-bg | --ui-danger / --ui-danger-surface | Error/destructive action |

## Representative screen rationale

**Home:** shared shell, selective primary action, local search, recent items (not unproven continuation), activity shortcuts and SSD readiness. No large promotional hero inside the app.

**Library:** local query, category filters, result count and sparse cards. Three synthetic items exercise ready, app-needed and unavailable states. No new full-text mode or sort capability is promised.

**Item details:** deliberate reading hierarchy, exact location, provenance and recovery. Opening is simulated; no external application/file handoff occurs. The source-unavailable state retains title/query context and explains reconnecting rather than offering online fallback.

The narrow mode is a responsive desktop proposal, not a mobile PWA screen. Production controls/data remain governed by existing contracts. Gallery removal demonstrates clearing synthetic activity only, never source deletion.

## Approved v0.3 component refinement

See brand PR #1 (private brand archive). Signature buttons use graphite/white with a decorative lime arrow; selected controls use lime; supporting surfaces use pale green. Routine buttons retain 8 px corners; inputs 10 px, cards 20 px, panels 24 px. `Button variant="signature"` and `Surface tone="tint"` are shared opt-in components. Root `data-brand="offlink"` is required; existing production screens remain legacy. Palette approval does not approve screen migration.
