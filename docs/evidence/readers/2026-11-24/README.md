# External reader verification — 2026-11-24

Installed the official Calibre 9.19.0 macOS app after strict code signature and Gatekeeper notarization checks. Verified its standalone viewer bundle ID and signing team, corrected the handoff requirement to match that identity, and restarted the loopback server.

All six authenticated catalog handoffs returned `opened`: EPUB/MOBI to Calibre and PDF to Preview, each from the Docs and Read folder-scoped catalogs. Calibre’s processing cache reports `finished` for all four ebook fixtures. Preview held both PDF fixture paths open. These are native launch/load checks; visual page inspection could not be completed because desktop/browser automation stalled and became unavailable.

The two focused reader regression tests passed. Six generated `OFFLINK-…-verification` files remain in Docs and Read for manual review. Existing user documents were not opened or modified. No software was auto-downloaded by the app; the installation was explicitly requested by the user. The downloaded installer remains in temporary storage.

See `external-handoffs.json` for exact source, hash, app identity, paths, and API results. No credentials are included.
