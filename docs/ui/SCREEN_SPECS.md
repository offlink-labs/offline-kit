# Desktop screen specifications

Current through the saved layout and table sizing update in PR #55. The shared top navigation presents Home, Chat, Search, Library, Download and Settings, with Drive status available alongside them. [Visual design system](VISUAL_DESIGN_SYSTEM.md)

## Home

The split hero pairs **INDEPENDENT BY DESIGN.**, **Your offline workspace**, a personalized greeting and local search with **Local readiness**. Show free GB, a rounded fill proportional to free bytes divided by total bytes, and the total capacity. Inset the meter 5 px from the content edge and pad the gray track by 5 px. Below it, show three icon rows in order: drive/catalog, browser network status, local model. Drive status in the navigation separately summarizes **used** storage.

Keep the seven activity shortcuts and **Pick up where you left off**. **Ready offline** defaults to cards on first use. Home, Search and Library each restore their own last layout choice when reopened in the same browser profile. Place the card/table toggle immediately before **View library**. The table shows Name, Type, Size, Format, Source and Offline support. Either layout opens the same Library item.

## Chat

The composer asks about local sources and explains that messages stay on the device and drive. The side panel starts with the shared model dropdown and brain icon, followed by live network status. Report missing models and local runtime problems separately. Below the divider, **Conversations** contains the history and its actions. The rounded composer owns the focus treatment. Settings controls SSD history, retention and session-only use. [Privacy and retention](../UI_PRIVACY_AND_RETENTION.md)

## Search

Pair local catalog search with a side panel containing **Local catalog**, live **Online** or **Working Offline** status, and rounded recent-search rows with recall and delete actions. Enable web search only for a nonempty query while the browser reports online. Local searches stay local. Place type, readiness and source filters together. Category, readiness and **Metadata-only match** tags share a 1.75 rem minimum height. Category and metadata tags use the neutral gray surface, and readiness retains its semantic color.

Search opens in the saved Search layout, defaulting to cards. Use **Card view** or **Table view** beside **All sources** to switch layouts while keeping the current query and filters. The table shows Name, Type, Size, Format, Source and Readiness. Selecting a name opens the Search details dialog. Implementation PR #52

## Library

**Browse by category** uses a two-column grid of labeled buttons. Show each icon directly on its button and highlight the selected category in lime. Place the shared card/table toggle immediately after **All sources**. Both layouts use the same filtered items, pagination and details. The Library table ends with **Readiness** and supports registered apps and installers as well as files.

Use pill-shaped **Preview**, **Open**, **Locate** and **Delete from SSD** actions according to capability. The graphite Open picker lists compatible configured apps detected on the device. Choosing a program launches that file. Eligible Office files also offer **Open → Google** in item details. A successful confirmed copy opens in the same tab. **Disconnect Google** is an underlined text action. The × on an action notice dismisses the message and returns focus to the detail heading. The separate detail close control returns focus to the item. [Google copy flow](GOOGLE_DRIVE.md)

## Download

Pair the introduction with a top-aligned **Choose a pack** panel and shared dropdown. Align this panel with the width of **Plan preview** below. Pack cards place the rounded **Preview plan** action at the upper right. Show source, license, estimated transfer and storage requirements before the explicit **Start download** action. Use the graphite and lime primary treatment. Keep progress, cancellation, verification, failure and retry states visible as applicable.

## Settings

Pair the introduction with **Appearance** controls for theme, text size and motion. In the desktop grid, **Apps** sits below **User info**. **Memory** sits below **Local model**, followed by **Storage & catalog**. Preserve those groupings when stacked. Use the shared dropdown for model selection, labeled switches for preferences, and graphite pill buttons with lime checkmarks for **Save name** and **Change memory**. Explain retention changes and confirm destructive actions.

## Accepted Maps integration — 2026-11-15

Target screen: a full-area MapLibre viewer with global context, visible attribution, zoom controls, coverage and installed-region status. Desktop place details use a side panel; phone details use a bottom sheet. Until MAP-05 is implemented and accepted, explain that place search is unavailable rather than presenting a nonfunctional search box.

MAP-05 adds a desktop Maps search control with clearly named city/country and installed-region address/POI scopes. Show installed index coverage and snapshot date, bounded results with administrative context, source and match type, and a map-centered detail view on selection. Support keyboard operation, visible focus, announced result counts and no-results states. Missing, stale, corrupt or incompatible indexes explain their limits and offer the applicable install, update or recovery action. An empty result names the indexes searched. Search never implies an address index, street tiles, directions or phone-local availability that has not been verified. The phone search layout and offline lifecycle require separate MAP-04 device evidence.

Region preview shows extent, zoom, source date, license, transfer bytes and peak storage requirement before consent. Download management shows progress, cancel/retry, verification and recovery. Import uses **Scan map imports**. Removal identifies the installed region/version and preserves global context, shared assets and saved user data. Missing detail, absent indexes, corrupt/incomplete packages and disconnected SSD each have an explicit explanation and recovery action. Styling and accessibility follow [Maps design](../maps/MAP_DESIGN.md). These screens remain targets until MAP acceptance evidence exists.

## BR-02 migration status — 2026-11-16

BR-01 is approved and BR-02 desktop screen appearance was approved on 2026-11-17. The shell and all six screen bodies use the OFFLINK v0.3 components and scoped palette. Embedded Maps remains inside its explicit boundary. Existing navigation, capability, preview, provenance, privacy and destructive-action semantics are preserved. Screen-reader and target-device release checks remain open; see [BR-02 evidence](../product/BR_02_CONTINUATION.md).

## Responsive screen amendment — 2026-11-18

Follow the normative [RWD review](RESPONSIVE_REVIEW.md). Shell navigation collapses
through tablet portrait widths while connection state stays visible on every tab.
Compact Chat makes history optional, preserves drafts through viewport changes and
keeps composing available in short viewports. Persistence/deletion is governed by
[the implemented privacy contract](../UI_PRIVACY_AND_RETENTION.md), superseding the
Chat TBD above. Phone Library/Search detail navigation and Download choose/review
steps are implemented by P2 at content widths ≤760px. Back preserves filters,
selection and scroll position; explicit transfer confirmation is unchanged.
See the RWD record for fixture evidence and outstanding physical-device checks.

## Integrated Library and Search update

See [unified Search](UNIFIED_SEARCH.md), [Music](../music/USER_GUIDE.md), and
[receipt-backed content](../knowledge/content-ai-provenance.md) for the current
combined behavior. Empty base categories keep the shared table presentation;
additional category buttons scroll inside the fixed-height collection picker.
