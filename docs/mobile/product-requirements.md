# Mobile product requirements

Status: proposed. Scope: iPhone connected directly to the SSD, with a separately installed PWA.

## Goals

- MOB-R01: Launch the installed PWA offline after a successful initial HTTPS installation and cache readiness check.
- MOB-R02: Select the attached SSD library through browser-supported file controls, then browse and search its exported catalog.
- MOB-R03: Open supported content with minimal phone storage. Any temporary copying by the browser must be measured and disclosed.
- MOB-R04: Let users explicitly choose individual items or packs to save to the phone, see the size first, and remove those copies easily.
- MOB-R05: Preserve useful catalog navigation and reading positions when the drive becomes unavailable. Offer folder reselection when needed.
- MOB-R06: Support equivalent core tasks in Safari and Chrome with capability detection and clearly explained fallbacks.
- MOB-R07: Hand selected files to compatible external apps and explain how edited copies return to the SSD.
- MOB-R08: Provide optional Google Drive selection, import, export, and editor links when online.
- MOB-R09: Reuse OFFLINE-KIT's visual language and content contracts across desktop and mobile.
- MOB-R10: Keep content transfer, cloud access, and deletion explicit. Baseline offline use needs no account.

## Delivery scope

The [UP-00 unified product baseline](../product/README.md) adds shared frontend/service contracts and cross-device acceptance requirements. UPI-01–05 coordinate desktop/mobile integration, including explicit supported reading-progress/bookmark transfer before a unified-core beta claim.

MOB-01 proves the critical storage workflow. MOB-02 through MOB-06 deliver the core companion. MOB-07 adds Drive and MOB-08 produces a beta. MOB-09 covers specialized readers. MOB-10 measures and, where viable, implements browser-local AI.

Initial readers cover bounded text, images, PDF, and compatible audio/video. EPUB, ZIM, maps, and AI require dedicated implementations and evidence before support is advertised. Concept images may depict these later capabilities.

## User journeys

1. Install from HTTPS while online, add to Home Screen, wait for offline readiness, connect SSD, unlock it in Files if needed, and select an approved content folder and its catalog. Add other content folders separately; never require selecting the whole SSD or moving originals.
2. Browse by type or search titles/tags, open a selected file, and resume position on returning.
3. Select a pack or files, review total bytes, save with progress, unplug the SSD, open completed copies, then remove selected phone content.
4. Open a document in another program, edit, export to the chosen SSD destination, and refresh the catalog from the Mac.
5. Connect Drive, select specific files, import or export with explicit confirmation, and disconnect the account when desired.

## Product boundaries

The iPhone executes browser-compatible code cached on the phone. Source and release artifacts may also be carried on the SSD. Desktop Python services, Ollama, shell commands, and Mac installers are desktop capabilities. The PWA starts from an HTTPS origin during initial installation.

The provisional iPhone folder-selection baseline is iOS/Safari 18.4 or later, subject to the [compatibility gate and limited fallback](compatibility-and-validation.md#browser-prerequisites-and-fallbacks). Chrome and Home Screen contexts require separate device evidence. Older or unsupported browsers may browse a separately selected catalog and open individually selected files where tested; they do not meet the full folder workflow requirement.

## Success measures

Record first launch and catalog load times, selected-file read latency, video seek behavior, temporary storage growth, retained phone bytes, reconnect steps, and recovery success. MOB-01 establishes measured baselines before numerical performance promises are approved.

Acceptance requires supported workflows to function in airplane mode with Wi-Fi disabled and the SSD attached where required. Record OS/browser versions, device model, file sizes, and installed/browser mode for every hardware result.

## Accepted Maps integration — 2026-11-15

The accepted [Maps requirements](../maps/PRODUCT_SPEC.md) extend specialized-reader scope. A phone can opt into regional packages and optionally the global overview; it must not mirror the SSD automatically. Offline readiness requires the shell, renderer, styles, glyphs, sprites and selected data to be local and verified. Geographic search/routing are available only with their own installed datasets and engines.

Distinguish phone-local from Pi/desktop-connected mode. Loss of a host must produce an unavailable state unless the relevant local copy is verified. Direct encrypted-APFS access, persistent file grants and storage durability remain subject to actual-device validation. These requirements do not change the recorded status of any MOB milestone.
