# Third-party application handling

OFFLINE-KIT coordinates with specialist Mac applications; it does not bundle or silently install them. Applications run from macOS. The encrypted SSD stores content and may hold reviewed installers and offline assets. This document is the shared contract for application selection, staging, detection, handoff, and acceptance.

## Current application choices

| Capability | Selected application | Readiness |
| --- | --- | --- |
| ZIM reader | Kiwix | Handoff implemented and opened the local Wiktionary ZIM with Wi-Fi off on 2026-11-14 |
| Code editor | Visual Studio Code | Handoff implemented and opened `main.py` with Wi-Fi off on 2026-11-14 |
| Additional code editor | Zed | Requested as a repository-folder handoff alongside VS Code; implementation and target-Mac acceptance are pending. Do not install Zed as part of this integration. |
| Office suite | ONLYOFFICE; LibreOffice fallback | ONLYOFFICE is the default; its local DOCX/XLSX/PPTX/ODT edits were saved. LibreOffice 26.2.7.3 named handoff and an isolated DOCX→ODT→DOCX round trip passed 2026-11-15. Disconnected acceptance remains pending. |
| Audio/video player | VLC | Named media handoff implemented for common audio/video formats; official 3.0.24 Apple Silicon DMG hash, image checksum, and detached VideoLAN OpenPGP signature verified; app bundle copied to `/Applications/VLC.app`; the user confirmed hearing a temporary WAV and seeing a moving MP4 pattern through Library handoffs with Wi-Fi on. Disconnected acceptance remains pending. |
| Optional game | OpenTTD | Selected; integration and offline game assets pending |
| Local AI | Ollama | Existing runtime path; app status is represented through runtime readiness |
| Translation | Argos Translate | Runtime is selected; configured language packages still need provisioning and offline validation |
| Semantic retrieval | Sentence Transformers with `intfloat/multilingual-e5-small` | Optional; keep disabled until model/dependencies are staged and the 8 GB M1 memory and quality gate passes |

## Shared contract

- Keep Mac applications in their normal user or system Applications folder. Treat an SSD installer as staged material, not an installed app.
- Library → Apps shows **Install app** for missing apps and **View in Finder** for installed apps. The installation panel includes a collapsed **Already installed? Find the app** path editor. **Browse files** uses the local macOS application picker to choose an installed `.app` bundle from the Mac or mounted SSD; the selection only fills the path field. **Save app path** still requires confirmation and verifies the application. Staged installer rows have no app path control. Refresh installed app status from the same table view. Settings remains for workspace preferences, local model selection, memory, and diagnostics.
- Keep staged installer files in `installers/staged/` and reference them from the Apps catalog without copying them into `knowledge/apps/`. Registered provisioning metadata remains authoritative when available; otherwise label a discovered staged file as having unrecorded provenance. Existing legacy files are not moved or deleted automatically.
- Detect only configured, allowlisted application locations. Check that the expected app bundle exists and is a directory; resolve the configured path without following an unexpected symlink. Installed-app readiness and staged-installer availability are separate states.
- Refresh detection when the user opens Library → Apps or requests refresh. Report `Installed`, `App needed`, or `Installer staged` with a useful next action. Do not infer successful installation from an installer file or from a remembered preference.
- If an app is missing, preserve the selected item and explain how to find or stage the installer. Never download or install silently. Installation requires a user-visible action and any normal macOS security prompt.
- Before staging, record exact version, architecture, minimum macOS, official source, license, local hash, and publisher signature/checksum evidence where available in the provisioning manifest. Keep downloaded artifacts out of Git.
- Accept a catalog item ID and a fixed app key from the UI. Resolve the real path server-side from the catalog; never accept a client-supplied filesystem path, URL, or command. Restrict each app to compatible item types and approved SSD roots.
- Require same-origin and CSRF checks, revalidate the SSD identity and item immediately before launch, and invoke Launch Services with a fixed app path and argument list. Never build a shell command from item data.
- Keep local content usable without network. First-run flows must not fetch required assets behind the user's back. Label any optional online download clearly and require the existing explicit review/confirmation flow.
- On launch failure, retain the selected item and show which app is missing or failed and the next step. Record acceptance evidence separately for fixture tests and actual target-Mac checks.

## Implemented handoffs and verification status

The local browser API currently implements named Kiwix, VS Code, LibreOffice, and VLC handoffs. A Zed handoff for managed repository folders is planned under REP-05; it is not implemented or acceptance-tested. Any implementation must validate the managed repository identity server-side, use a fixed app key and configured bundle, and must not require or install Zed's optional CLI. Existing file handoffs validate item type, SSD path and mount identity, use same-origin/CSRF protection, and launch via macOS `open -a` using a configured bundle. Office formats supported for handoff are DOC/DOCX, XLS/XLSX, PPT/PPTX, and ODT/ODS/ODP. VLC handoff applies to MP3/M4A/FLAC/WAV/OGG/AAC/AIFF audio and MP4/MKV/MOV/WebM/AVI/M4V video in the media catalog; game ROMs and unrelated files are excluded. The Kiwix CLI also resolves a registered local ZIM and detects user-level or system-level Kiwix bundles.

Automated fixtures cover app-bundle detection, missing-app behavior, compatible item restrictions, unsafe paths, and mocked launch calls. Kiwix and VS Code have fixture/API coverage and a real offline handoff pass on the target Mac. LibreOffice's official 26.2.7 Apple Silicon DMG is staged at `installers/staged/LibreOffice_26.2.7_MacOS_aarch64.dmg`; its SHA-256 matches the publisher mirror list and `hdiutil verify` reports a valid image. With the user's approval, the app was copied through the standard macOS app installation path to `/Applications/LibreOffice.app`, then launched through the macOS app UI; LibreOffice's Start Center and a blank Writer document were visible. The bundled `soffice --version` reports 26.2.7.3. No security policy was bypassed. The `open -a` command-line path returned Launch Services errors on this host, while the normal app UI launch succeeded. Office-file open/save and disconnected handoff acceptance remain pending; record exact evidence in [preview and handoff acceptance](PREVIEW_HANDOFF_ACCEPTANCE.md). [Search/Library checks](evidence/m6-search-library/README.md) retain the earlier fixture-only scope.

VLC's official 3.0.24 arm64 DMG is staged at `installers/staged/vlc-3.0.24-arm64.dmg`; its SHA-256 matches VideoLAN's published sidecar, `hdiutil verify` reports a valid image, and the detached OpenPGP signature verifies against the key fingerprint published in VideoLAN's official key directory. The app bundle reports version 3.0.24 and minimum macOS 10.7.5. macOS `codesign --verify --deep --strict` reports an invalid signature and `spctl` reports an internal Code Signing subsystem error; the same host errors affect installed Kiwix, VS Code, LibreOffice, Safari and Terminal. After recording the independent publisher verification, the standard app-bundle copy succeeded and VLC is present at `/Applications/VLC.app`. After a Mac restart on 2026-11-15, shell-side Launch Services commands still failed in this execution context (`lsregister -f` returned `-10822 from spotlight`; `open -a` returned `kLSNoExecutableErr`), while the user opened VLC through the Mac UI. The Library detected the configured app and handed off a temporary WAV tone; the user confirmed hearing it. In this follow-up, the Library handed off a temporary MP4 moving pattern and the user confirmed seeing it in VLC. Both tests ran with Wi-Fi on; temporary media was removed and the catalog refreshed. Disconnected playback acceptance remains pending. Fixture coverage validates supported media, mocked launches, missing-app guidance, and exclusion of ROMs and unrelated files.

## Add a new application

1. Name the capability, app, supported file types, and expected install locations.
2. Add allowlisted detection and a typed handoff; add fixture coverage for installed, missing, invalid-path, and launch-failure cases.
3. Stage the official installer and any offline runtime assets with provenance and hashes; do not run installers during staging.
4. Install through a user-visible macOS flow, then refresh readiness.
5. Test open, save/write behavior where relevant, failure guidance, and disconnected operation on the target Mac. Record the app version and exact evidence.

The current named UI handoff scope covers Kiwix, VS Code, ONLYOFFICE (default office editor), LibreOffice (fallback), and VLC. Online DOCX handoffs are implemented; ONLYOFFICE local editing and LibreOffice DOCX format round-trip have been exercised. Disconnected office/VLC acceptance remains pending; OpenTTD remains optional. See the root [implementation plan](../IMPLEMENTATION_PLAN.md) for priorities.

## ONLYOFFICE selection — 2026-11-15

User selected ONLYOFFICE subject to working integration. The live Library button opened `projects/office-comparison/kit-guide.docx` in ONLYOFFICE with the saved marker, image and table visible. Office handoffs now list ONLYOFFICE first and LibreOffice second; the generic Open action selects the first available editor. Both named actions remain available. The ONLYOFFICE bundle path is configurable in Library → Apps. Finder associations were not changed.

File-picker automation was bypassed through the existing fixed-bundle `open -a` handoff. A normal restart with `--disable-gpu` restored blank ONLYOFFICE editor panels during testing; this was a session workaround, not a persisted preference or a proven GPU root cause. Wi-Fi remains on at the user’s request, so these checks are local-file acceptance, not disconnected acceptance.

## LibreOffice fallback check — 2026-11-15

The local Library item `projects/office-comparison/kit-guide.docx` was sent to the named LibreOffice handoff. The CSRF-protected `/api/items/{id}/open` request returned HTTP 200 (`status: opened`), and macOS `lsappinfo` identified LibreOffice 26.2.7.3 as the foreground app. To avoid changing the SSD source, a temporary copy was converted DOCX→ODT→DOCX with LibreOffice. Extracted document text was preserved; LibreOffice joined a fixture line-wrap split (“Apple S ilicon” → “Apple Silicon”). The temporary files were removed. Wi-Fi stayed on. This verifies online DOCX handoff and a local open/save format round trip; offline handoff remains pending. No claim is made about XLSX/PPTX/ODT fallback round trips in LibreOffice.

Detailed installation provenance, comparison results and screenshot are on the SSD at `/Volumes/OFFLINE-KIT/office-comparison/2026-11-15/RESULTS.md`. Earlier LibreOffice-pending notes above are historical.

Validation: 428 full regression tests passed before the label correction; 22 focused web tests passed after it, including editor order, fallback and registered app names. TypeScript checking, production Vite build, shell syntax and whitespace checks passed. Read-only Make planning passed. Existing unrelated M8 edits were retained.

## Microsoft alternatives and Google copies

Installed Word, Excel and PowerPoint are mapped only to their corresponding office document families. ONLYOFFICE stays first, followed by LibreOffice and the relevant Microsoft app. Google Docs/Sheets/Slides are optional online copies with explicit account/file confirmation, never an offline fallback. See [Google Drive workflow](GOOGLE_DRIVE.md).

## Missing app setup

Library → Apps provides one **Install app** action on rows marked **App needed**. The inline installation panel shows program information and download options. Its **Already installed? Find the app** section offers **Browse files**, which fills the path field using the existing macOS picker. Saving remains explicit and validates the app.

**Review staged installer** shows a safely present provisioning artifact explicitly associated with the app by an `app_id` matching its registered app key. Filenames are never used to infer compatibility. The review shows the path and verification limitations, with instructions to locate the file in Finder and follow normal macOS installation prompts. Listing an installer does not verify its publisher or launch it. Unregistered staged files remain visible in the Apps catalog but are not automatically matched.

**Get installer** opens the registered HTTPS download page in a new tab and states that internet is required. If no download is registered, setup gives system-app guidance. **Check again** refreshes detection at the configured path and returns to the Library row when the app is found; otherwise it explains how to locate an alternative installation. Setup never starts a download or installer automatically. Content-pack Download navigation is unchanged.

## Metadata validation and source review — 2026-11-27

`config/app-metadata.json` now records names, publisher websites, download pages (or explicit bundled-macOS status), license descriptions, license references, and dated source-review evidence for all 13 apps in the current integrated checkout. This includes OpenCode, Zed and RetroArch. Zed's distributed app terms are distinguished from its source-code licenses; RetroArch cores retain separate license requirements. Preview has no separate installer.

The official download pages were fetched on 2026-11-27. VideoLAN and Apple required direct HTTP fetching after the web fetcher was blocked; both returned HTTP 200. OpenCode's MIT license was checked through its official repository license API. Zed's licensing distinctions are documented at https://zed.dev/software-overview and RetroArch's at https://docs.libretro.com/development/licenses/. Source reviews attest to publisher pages, not future downloads or binary safety.

Four staged installer records are linked by `app_id` in the default provisioning manifest: LibreOffice 26.2.7 and 26.8.3, VLC 3.0.24, and ONLYOFFICE 10.0.0. The LibreOffice and VLC records preserve the existing M1 provenance and their local hashes were rechecked. The M1 manifest also retains these explicit links. ONLYOFFICE's local SHA-256 matches the official release API digest at https://api.github.com/repos/ONLYOFFICE/DesktopEditors/releases/tags/v10.0.0; its exact release download URL is recorded. macOS signature, notarization and compatibility checks remain installation gates. No installer was downloaded or executed in this review.

Run `python3 scripts/validate_app_metadata.py` for offline completeness validation. The regression suite checks every key in `DEFAULT_APP_PATHS`, all metadata entries (including newer integrated apps), HTTPS sources, license references, source-review evidence, bundled-app exceptions, and installer associations across all provisioning manifests. An incomplete new app fails validation. The catalog now includes `application_installer` records, preserving their provenance instead of exposing them only as anonymous staged files.

### Install action for missing apps

An **App needed** row has one action: **Install app**. It opens an inline panel showing the program description, license, publisher website, official download link (internet required), and any explicitly linked staged installers. The previous row-level Download app, Set up app, and Configure path controls are replaced by this single entry point. Opening the panel never executes an installer. Installed-app rows show the **App installed** tag and **View in Finder**, which reveals the configured app bundle through the existing protected Locate endpoint. This does not launch the app.

The installation panel includes Check again and a collapsed Already installed? Find the app section containing Browse files and explicit path saving. Metadata validation requires a description for every registered app. Program and license links open in a new tab.
