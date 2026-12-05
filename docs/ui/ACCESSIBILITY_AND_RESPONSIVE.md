# Accessibility and responsive behavior

**Status:** Implemented in the M6 working tree with fixture keyboard, contrast, and narrow-window evidence; manual assistive-technology sign-off remains in [M6 acceptance](M6_ACCEPTANCE.md).

## Accessibility requirements
- Navigation, search, filters, dialogs, shelves and actions work by keyboard.
- Logical focus order, visible focus indicator and no keyboard traps.
- Semantic headings, landmarks, buttons and form labels; accessible names for icon-only controls.
- Announce selected filters, model status, transfer progress and errors to assistive technology.
- Never encode availability, warning or failure by color alone.
- Validate text contrast against WCAG 2.2 AA targets; support text scaling, high contrast and reduced motion.
- No autoplay; provide accessible controls/captions when a media viewer is implemented.
- Explain external app launches and internet actions before activation.

## Responsive behavior
First target is a desktop/laptop browser window on macOS; remain useful when resized.
- Wide windows show the horizontal navigation bar, split panels and multi-column card grids.
- Narrow windows use the labeled navigation menu and stacked panels. Card/table toggles retain accessible names and pressed states.
- Table headers stay visible as rows scroll. Keep horizontal scrolling inside the focusable table region and preserve keyboard access to item names.
- Essential status/actions are never hover-only. Avoid fixed-width layouts that cause page-level horizontal scrolling.

## Implementation verification
Check keyboard completion of primary flows; focus order/return after dialogs; screen-reader names/states for navigation, filters, loading, transfer progress and errors; contrast for text, borders, chips and status; layout at narrow/medium/wide widths; OS text scaling and reduced motion.

On 2026-11-12, headless Chromium at 780 px and 640 px with twofold CSS zoom showed no page-level horizontal overflow or clipped form/button controls on Library, Downloads, Chat, or Settings in a disposable fixture. This is a reflow proxy; headless browser zoom shortcuts did not change the zoom level, so actual 200% browser zoom remains a manual sign-off item. The frontend now moves focus to the visible view heading after navigation, identifies the selected conversation, announces search failures as alerts, and distinguishes loading from empty/unavailable settings and pack states. TypeScript and the production build passed. Actual VoiceOver announcements remain unverified.

## RWD amendment — 2026-11-18

The [responsive review and acceptance matrix](RESPONSIVE_REVIEW.md) supersedes
the generic medium/narrow guidance above for the shell and Chat. Through 1020px,
use collapsible labeled navigation and always-visible drive/catalog status with
expandable storage details. Compact Chat (content width ≤980px) uses collapsible
history, no fixed minimum room height, viewport-bounded message scrolling and a
reachable composer. Preserve drafts across resize and restore focus after history
actions. P2 compact detail/download flows are implemented: at content widths ≤760px, show
one step at a time with Back restoring list state, focus and scroll. Wider
content retains split panes; evidence and physical-device limits are recorded there.
