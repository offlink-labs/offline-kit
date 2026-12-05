# UI product brief

**Status:** Proposed  
**Target milestone:** M6 — local browser UI and mobile-ready service  
**Primary user:** One person using an encrypted external SSD on a MacBook Air M1 (8 GB RAM, macOS 14+).  
**Future direction:** A browser client may later serve a Raspberry Pi/iPhone setup; that is not a promise of the first UI release.

## Product purpose

Give users one friendly starting point for discovering and using files, local tools, models and reference material in OFFLINE-KIT. Help users act: chat, search, read, explore maps, work with code, listen, watch, play, and add content when online.

## Technical direction

Use a React + TypeScript single-page frontend built with Vite. FastAPI serves the compiled frontend assets and the local application API from the same loopback origin. Keep frontend source and backend application code in tracked repository paths; do not make the ignored projects directory the only source of the dashboard. Node.js and npm are build-time tools, not runtime requirements after the static bundle is built. Runtime assets, fonts and icons are local; no CDN, remote font, hosted AI, or telemetry dependency.

## Experience principles

1. **Activity first.** Home starts with useful tasks, not a wall of files.
2. **One library.** Documents, repositories, maps, apps, archives and media are browsed in one place, with clear filters.
3. **Offline is first-class.** Search, reading and local inference must not depend on internet. Internet-only actions are labeled before launch.
4. **Trust through status and provenance.** Show whether an item is ready, needs an app, needs a download, or is unsupported. Retain source, license and version details where available.
5. **Simple surfaces, capable tools.** Keep the UI uncluttered; hand off to specialist apps where that provides a better experience.
6. **Safe by default.** Downloads and writes are explicit, bounded and cancellable. Never execute repository content or install host apps implicitly.

## First-release scope

- Home with activity shortcuts and useful shelves.
- Local AI chat with selected model and readiness.
- Unified local catalog search and category browsing, respecting the index's actual capabilities.
- Library filters for Docs, Repos, Maps, Apps, Kiwix, Read, Music, Movies and Games.
- Item details with provenance, availability and a suitable open action.
- Download planning for registered content sources; user confirms network transfers.
- Settings for user display information and model selection/status.
- External app handoffs for Kiwix, VS Code, local AI runtime and an office suite once selected.
- Honest empty, unsupported, missing-app, offline and insufficient-space states.

## Out of scope for the first UI

Replacing the CLI; a full GIS suite, office suite, code editor or Kiwix client embedded in the UI; public or multi-user hosting; remote access; cloud AI; automatic app installation; unbounded web crawling; guaranteed full-text search for formats whose adapters only index metadata; generated answers presented as authoritative medical or emergency advice.

## Success criteria

A user can launch the local UI, see kit state, find an indexed item, understand its provenance and limitations, and open it using an available local viewer. The user can start local chat and identify the active model. When a task needs internet or an external app, the UI says so before handoff. No core read/search/chat path makes an unannounced network request.
