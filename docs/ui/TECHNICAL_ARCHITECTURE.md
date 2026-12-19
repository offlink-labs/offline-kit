# UI technical architecture

**Status:** Proposed M6 implementation baseline  
**Scope:** Mac-first local browser UI. The read-only catalog slice is implemented; later APIs and controls remain proposed.

## Repository findings

The tracked repository retains a minimal FastAPI health-check template for the ignored `projects/offline-lab` project. The tracked browser source is in `frontend/` and `src/offline_kit/web.py`; the first slice served search and item metadata, and the next adds bounded text previews and fixed app handoffs. The ignored project is not production UI source.

## Recommended stack

- **Frontend:** React + TypeScript, built as a client-side single-page app with Vite.
- **Styles:** CSS Modules plus shared CSS custom properties for the parchment design tokens. Avoid runtime style/CDN dependencies.
- **Backend:** FastAPI remains the local server and API owner.
- **Delivery:** FastAPI serves the compiled Vite assets and the local API from the same origin, bound to 127.0.0.1 by default.
- **Build tools:** Pin an exact Node.js LTS and npm version (for example through `.node-version` and `packageManager`) with a committed lockfile. They are build-time tools; the browser runtime uses prebuilt local assets and does not need Node/npm.
- **Suggested tracked layout:** `frontend/` for React source and package files; `src/offline_kit/web/` (or an equivalent tracked Python package) for the FastAPI UI/API application. `frontend/dist/` is generated output, not source: the release/package build must include the verified compiled bundle as FastAPI package data, with a checksum/manifest. Final paths should be reconciled with the actual repository before coding.

This is a design recommendation based on the project constraints: the UI has rich local interactions, while FastAPI already owns the local Python services. Server-side rendering and public SEO are not needed for the Mac-first local app, and adding a second runtime web server would duplicate responsibilities.

## Runtime and offline contract

1. The compiled JS, CSS, icons, fonts and any UI placeholders are local assets. No runtime CDN, Google Fonts request, remote image dependency, analytics or hosted AI fallback.
2. Home, local search, browsing, reading supported formats and local chat remain usable when the Mac has no internet, provided the local server, SSD and required model are available.
3. Downloads and Google web search are explicit online actions. A local search query is never sent to an external provider automatically.
4. Node/npm and package resolution are build-time concerns. The pinned package-manager cache, Node artifact, lockfile, and compiled-bundle manifest must be staged for an offline rebuild; do not imply that a new checkout can rebuild offline without them.
5. The browser UI is available only while the local FastAPI process is running. Offline availability does not mean the page works after that server has stopped.

## API boundary

FastAPI owns catalog truth, source provenance, mount/index/model readiness, download state, chat/model requests and app detection. The browser renders returned state and must not infer availability from filenames alone.

Keep the existing root SPEC API targets as the contract baseline: health, search, sources, file metadata/open, explicit indexing, and local ask. Add typed request/response models before implementing the UI for download planning/jobs, settings/model selection, retention/deletion, and registered app launches. UI persistence follows the normative [privacy, memory, and retention contract](../UI_PRIVACY_AND_RETENTION.md), including SSD-local state and source-file preservation. Preserve CLI behavior and use structured errors that the UI can render.

For long-running operations, define job IDs, progress, cancellation and terminal states. Prefer simple HTTP requests plus status polling for download jobs initially; use a streaming HTTP response for model output if the chat experience requires it. Do not add WebSockets unless a demonstrated bidirectional requirement needs them.

## Safe file and application handoff

Browsers should not receive arbitrary filesystem access. A user action passes a canonical catalog item ID and a named action to FastAPI. The backend looks up the approved path and configured app, verifies containment within allowed roots, and invokes the allowlisted app with an argument list and no shell. The API does not accept arbitrary command strings or arbitrary paths from the client. Keep file previews limited to explicitly supported formats and preserve the root SPEC prohibition on arbitrary file-server or shell-execution endpoints.

## Local service security

- Bind to loopback; do not enable LAN access by default.
- Serve UI and API same-origin; avoid permissive CORS.
- Validate Host and Origin for state-changing requests; add CSRF protection where browser requests can mutate state.
- Apply a restrictive Content Security Policy with scripts/styles/assets served locally.
- Set `Cache-Control: no-store` on chat/history/settings responses. Browser storage may contain non-sensitive presentation preferences and the packaged launcher credential governed by the [credential lifetime contract](../UI_PRIVACY_AND_RETENTION.md#packaged-launcher-credential-lifetime). Browser restoration may persist that credential. Never cache prompts, responses, citations, or conversation-owned artifacts.
- Never log chat content, credentials or sensitive file contents by default.
- Treat indexed documents and repository contents as untrusted data, not executable instructions.
- Ensure network-required actions are visibly labeled and explicitly confirmed.

## Fonts and licensed assets

Use the agreed Poppins headings, Lexend interface/reading text and JetBrains Mono code styles from the visual design system. Bundle local font files and their source/license notices. If assets are subsetted or modified, preserve the relevant license terms and document the transformation.

## Verification requirements for implementation

- Build from the committed lockfile and serve the production bundle through FastAPI.
- With networking disabled, confirm no external asset requests and verify local search, supported browsing and model-dependent chat behavior.
- Confirm the UI reports missing SSD, index, model and app states accurately.
- Test API path traversal rejection and ensure launch actions cannot invoke arbitrary commands.
- Exercise keyboard navigation, visible focus, screen-reader labels, resize behavior and reduced motion.
- Verify cancellation/error behavior for downloads and model requests in a temporary SSD fixture.
- Verify the privacy contract in a temporary SSD fixture: auto-save-off sessions, 90-day default expiry, immediate confirmed retention cleanup, scoped/global deletion, source-file preservation, no-store responses, and backup exclusion.

## Accepted Maps integration — 2026-11-15

The accepted [Maps architecture](../maps/ARCHITECTURE.md) adds MapLibre GL JS, a PMTiles protocol adapter and fully local style dependencies to the existing frontend. FastAPI will expose verified, path-confined asset/range endpoints; no arbitrary filesystem paths or implicit remote tile fallback. Bound seek concurrency/cache memory and handle removable-SSD loss. This is pending implementation; retain existing desktop sensitive-state persistence restrictions.
