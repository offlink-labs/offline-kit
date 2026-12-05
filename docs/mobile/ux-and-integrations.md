# Mobile UX and integrations

Status: proposed. [Concept screens](mockups/README.md) illustrate appearance and states.

## Navigation and screens

| Screen | Main actions and states |
| --- | --- |
| Onboarding | Install readiness, Select SSD folder, Browse saved content |
| Library | All sources/My SSD/Drive selector, categories, Continue, visual shelves or document rows |
| Search | Query, source/type filters, matching title and metadata, available/unavailable results |
| Saved | Total app/content/cache usage, sort by size, item/pack selection, remove copies |
| Item details | Preview, title, type, size, source, Open, Save to iPhone, Share file |
| Reader/player | Content, back navigation, position, text or media controls |
| Settings | Sources, Drive connect/disconnect, storage, text size, theme, version/update |
| Reconnect | Cached catalog with saved items usable and Select SSD folder recovery |

Bottom tabs are Library, Search, Saved, Settings. Full-screen readers hide bottom navigation. Preserve the current item while selecting a source. Filter category and source separately.

Availability labels use text and icons: On iPhone, SSD available, Select SSD folder, Google Drive (online required). A selected folder is not a guarantee of future access. Reader loading, unsupported format, empty results, no saved content, quota failure, copy cancellation, corrupt catalog, and expired authorization need explicit states.

Onboarding selects one approved content folder at a time, with Add another folder for other SSD roots. Explain that selecting the whole drive is unnecessary and that the browser may temporarily stage files in a selected folder. Unsupported folder selection offers the [limited catalog/individual-file fallback](compatibility-and-validation.md#browser-prerequisites-and-fallbacks), with its limits visible before selection.

Item details preserve source URL, rights/attribution, edition, publication date and last source review according to the [provenance mapping](storage-and-content.md#provenance-mapping). Use labels such as Publication date unknown, Source review date unknown, Local copy matches catalog, and Publisher authentication not established. Do not collapse integrity, source freshness and publisher authentication into a single Verified badge. Display medical edition/use limitations and travel staleness warnings even when a local copy's checksum passes.

## Design system

Reference [desktop visual design](../ui/VISUAL_DESIGN_SYSTEM.md). Keep Poppins headings, Lexend interface/body and JetBrains Mono code. Bundle licensed fonts. Offer a user-selectable serif reader style.

Mobile concept overrides are canvas #F7F5EF, surface #FFFEFA, text #242722, muted #686D64, olive #465B43, border #E2E3DA. These are scoped proposals to reconcile with desktop tokens during MOB-02. Use 16–20 px page gutters, at least 44 px touch targets, safe-area insets, visible focus, accessible labels and tested contrast. Support larger text, landscape, VoiceOver, keyboard use and reduced motion.

Concept artwork, storage figures and reader text are placeholders. Normalize logo, icons, navigation labels and artwork before implementation. Reader capabilities illustrated by EPUB are subject to the relevant milestone.

## Save and remove flows

Save to iPhone opens an item/pack chooser with sizes and total bytes. Downloads remain opt-in. Show progress and cancellation, then verify before showing On iPhone. Saved supports sorting, multiselect and a removal action that states reclaimed bytes. Removing content must never be confused with deleting the SSD original.

## External apps

Use a user gesture and navigator.canShare({files}) before invoking file sharing. iOS controls available recipients. The PWA cannot promise launching a specific app, receiving an edit callback, or editing the original SSD path through a shared copy.

Provide documented Files/compatible-editor opening and export workflows. DOCX maps to Docs/Word/Pages, XLSX to Sheets/Excel/Numbers, and PPTX to Slides/PowerPoint/Keynote. Test each advertised workflow and its offline limits. Explain the destination of the edited file and require explicit export back to the SSD when necessary. Detect the revised content on catalog refresh.

## Google Drive

Integrate Google Picker and Google Identity Services using drive.file authorization where sufficient. Support explicit Import from Drive, Save a copy to Drive, and Open in the corresponding Google editor. OAuth client IDs and restricted API keys are deployment configuration. Never bundle a client secret.

Google-native documents require export to a supported offline format. A link or shortcut alone is not an offline document. Preserve Drive identity/revision separately from the SSD schema. Show export conversion limits, keep source and local copy provenance, and confirm overwrites.

Core offline tasks remain available without Google login. Drive operations require connectivity and fresh authorization. Handle popup/redirect restrictions in Safari and Chrome, cancelled login, revoked consent and offline transitions. Upload retry must avoid duplicate files. Background cloud sync is outside the first integration.

## Technical references

- [Safari folder selection](https://webkit.org/blog/16574/webkit-features-in-safari-18-4/)
- [WebKit storage policy](https://webkit.org/blog/14403/updates-to-storage-policy/)
- [Google Picker](https://developers.google.com/workspace/drive/picker/guides/web-picker)
- [Google Docs iOS formats](https://support.google.com/docs/answer/7068618?co=GENIE.Platform%3DiOS)
