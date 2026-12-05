# Reusable component specification

Current desktop component guidance through PR #55.

Build shared patterns before duplicating page-specific markup. Components must work with keyboard, expose accessible names and reflect offline state.

## Navigation shell
Persistent OFFLINE-KIT identity and destinations: Home, Chat, Search, Library, Download, Settings. Indicate current section. On small windows collapse to a labeled menu with predictable focus. Keep connectivity/readiness and storage status compact.

## Search field and results
Search local catalog on Enter; provide clear action and empty-query behavior. Label local search. Google handoff is separate. Results show title, content type, concise excerpt/metadata, path/location, availability and provenance. Mark metadata-only matches distinctly.

## Activity card
Use an icon and a short label for each Home shortcut: Chat, Read, Explore maps, Write code, Listen, Watch and Play. Entire card is keyboard operable without nested controls.

## Content card and shelf
Cover/thumbnail with type-specific fallback, title, short metadata and readiness. Used in shelves such as Pick up where you left off and Ready offline only when real data exists. Avoid hover-only actions; support keyboard and touch; label shelves meaningfully.

## Filter chips and sort
Filters: All, Docs, Repos, Maps, Apps, Kiwix, Read, Music, Movies, Games. Expose selected state semantically, not by color alone. Show active sort only when sorting is implemented.

## Readiness badge
Use canonical labels in INFORMATION_ARCHITECTURE.md. Pair status with icon/text and provide reason/next step in details. Never use a green dot alone.

## Item detail
Show canonical title/type, source URL, license, version/edition, verified date, size, local path and supported actions when recorded. Missing metadata says Not recorded. Keep provenance details out of crowded browse cards.

## Dialogs and notifications
Selecting a named local program in Open requests that handoff. Confirm external transfers, deletion and other actions that require explicit consent. Before transfer, show source, estimated bytes, destination, network requirement and cancellation. Report progress/errors in plain language; do not hide errors in transient toasts. A staged installer is not an installed app.

## Empty/loading/error states
Design states for loading, empty library, no matches, unsupported type, catalog unavailable, local service unavailable, and failed/cancelled transfer. Offer a useful next action and retain user input on retry.

## Shared dropdown and view toggle

Use `Dropdown` for catalog filters, Download pack selection, Chat and Settings model selection, and appearance controls. Keep an accessible label, pill outline, inset chevron and visible keyboard focus. Chat places a brain icon inside the leading edge. The Open picker uses the same control with the graphite action treatment.

Home, Search and Library use `ViewToggle` with **Card view** and **Table view** icon buttons. Group them under a descriptive accessible name and expose selection with `aria-pressed`. Store the layout separately for each tab in browser local storage. A new or cleared preference defaults to cards. If the browser blocks storage, the toggle still works for the mounted view. Tables have a sticky header, a focusable scroll region and horizontal scrolling within that region on narrow screens. Use shared file-size and source labels, uppercase format pills, and an operable item name.

## Connectivity and capability

Use the shared browser network subscription for initial state and subsequent online/offline events. This signal reports the browser’s connection state. Internet reachability, SSD presence, catalog readiness and model availability are distinct. Keep the local search and chat paths available according to their own prerequisites.
