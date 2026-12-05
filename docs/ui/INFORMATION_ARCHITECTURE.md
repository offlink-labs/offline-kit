# Information architecture

Current desktop navigation and catalog taxonomy.

## Primary navigation

| Section | Purpose | Main actions |
| --- | --- | --- |
| Home | Start common activities and resume recent items | Chat, search, read, map, code, listen, watch, play |
| Chat | Use the local language model | Start conversation, select model, inspect readiness |
| Search | Find across OFFLINE-KIT and optionally hand off to web search | Search local catalog; explicitly open Google Search |
| Library | Explore indexed content, configure apps, and review staged installers | Filter, inspect details, open or locate; configure apps in Library → Apps |
| Download | Discover registered packs and Kiwix editions | Preview plan, check size/license, opt in |
| Settings | Configure the local experience | User display info, model preference/status, memory controls and diagnostics |

The horizontal navigation bar places the workspace identity on the left, the six destinations in the center and Drive status on the right. On narrow windows it may collapse to a labeled menu while preserving destinations.

## Library taxonomy

- **Docs** — indexed documents and reference items.
- **Repos** — cloned code repositories and personal projects; distinguish ownership and update behavior.
- **Maps** — available offline geographic datasets; show region and viewer support.
- **Apps** — configured Mac applications and staged installers; distinguish installed status from installer availability. Installer files live in `installers/staged/` and are referenced in place. `knowledge/apps/` is not used as an installer location.
- **Kiwix** — local ZIM archives and editions.
- **Read** — books, articles and readable material, including eligible Kiwix content.
- **Music, Movies, Games** — media and game assets with compatible player/launcher status.

An item may appear in more than one filter, such as a ZIM archive appearing in Kiwix and Read. It retains one canonical catalog identity and provenance record.

## Search model

- Global search queries the local catalog first and works offline.
- Results may include content, repositories, maps, apps/installers, media metadata and supported archive metadata.
- Search must not imply full-text search for unsupported binaries or unparsed formats.
- Filters refine local results by type, availability and source where supported.
- A separate **Search the web with Google** action opens a browser/search URL. Label it as requiring internet.
- Never send a local query to an external provider automatically.

## Content versus applications

A content item is a file, pack, repository or dataset. An application is a viewer/editor/player/runtime. The item detail connects them: an available ZIM can be opened in Kiwix if the app is ready; otherwise show the app state and user-directed setup guidance.

## Readiness vocabulary

- **Ready offline** — item and required local capability are available.
- **App needed** — content exists; compatible app is not detected.
- **Download needed** — item is registered but absent locally.
- **Online action** — action needs network.
- **Limited support** — item is present, but only metadata or a subset is supported.
- **Unavailable** — item or service cannot be used; provide a reason and next step.

Status is specific to an action. A video may be ready for file browsing but need an app for playback.

## Accepted Maps integration — 2026-11-15

The target Maps viewer opens through Library/Browse → Maps and the Home map action. This initially reuses existing navigation; a separate top-level Maps tab is not required. Keep map content details, provenance and installed status accessible from the viewer. Download manages map package transfers and storage using the same package state as Maps.

Catalog search continues to find map metadata. Geographic search within Maps uses only installed gazetteer/places indexes (MAP-05) and names its coverage; catalog results must not imply address search. The delivered M4 dataset/native-viewer workflow remains available during migration. See [Maps requirements](../maps/PRODUCT_SPEC.md).
