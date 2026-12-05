# OFFLINK on the SSD

Launch the provisioned product with `bash /Volumes/OFFLINE-KIT/offline-kit/scripts/serve_ui_offline.sh` and open the printed localhost address. Reload any tab left open from the earlier build. The launcher serves the compiled frontend on the SSD. The product title is **Offline Kit** and the sidebar and browser tab use the approved O/slash icon without a dot.

The screen implementation comes from PR 42, the restricted offline build from its PR 43 follow-up (30a9e55), and the icon exports from PR 41 (brand asset commit 7e980cc). The release archive and both provisioning manifests use SHA-256 `df88b5d466c9bdc7d19c34ff45725efe982bd77811f81502cfff242ad1fc1a88`.

## On the target 8 GB M1

Disconnect networking, launch from the SSD and confirm the icon, branded Home and Library, and readability in light, dark and high contrast modes. With VoiceOver, navigate the sidebar, filter Library and open a preview. Check installed map tiles while panning and zooming. Open a real ZIM through Kiwix and try a local chat while observing response time and memory pressure. Record macOS/browser versions, the bundle hash and any failures.

## Installed build verification

The integrated Python suite passed all 503 tests. The guarded TypeScript/Vite production build passed offline. After installing the release on the SSD, each packaged UI file matched its served copy byte for byte. A local Chromium session used the launcher's SSD Python, backend, and real catalog. The approved sidebar icon loaded and Home, Library, Search, Download, Settings, and Chat rendered without browser page errors. This smoke check used a separate loopback port on the development Mac.

The main-based integration rebuilt this archive offline and reproduced the installed archive byte for byte. Every packaged UI asset also matched the copy served by the SSD launcher. The frontend, shared UI package and web backend match the tested SSD checkout at `c8438c0`.
