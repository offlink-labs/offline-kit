# Subject categories

## Accepted behavior

Subject categories are predefined and become visible when the indexed Library
contains matching content. Downloading another pack does not create another
category. Manual imports and files copied into the subject folders count after
indexing too. Visibility is independent of the current search and filters.

| Category | Destination | Pack IDs |
| --- | --- | --- |
| Programming | `knowledge/programming/` | `programming`, `data-science` |
| Medical | `knowledge/medical/` | `medical` |
| Survival | `knowledge/survival/` | `survival` |
| Books | `knowledge/books/` | `books-classics` |
| Travel | `knowledge/travel/` | `travel-official` |
| Global Info | `knowledge/global-info/` | `global-info` |

Programming also recognizes the existing `knowledge/data-science/` location.
Existing content stays in place. Subject membership supplements format categories:
a medical PDF can also appear under Docs and Read; ZIM archives remain under
Kiwix and Read. Existing general categories remain available when empty so that
users can import content into them.

A successful catalog refresh reveals populated subjects and hides subjects whose
last matching item has been removed. An empty search result does not hide a
populated category. Unfinished transfers do not count as category content.
Programming includes ZIP archives, which may provide metadata or extracted text
according to the existing indexer; category membership does not promise preview
or full-text support.

## Implemented behavior

1. Extend `packages/contracts/category-formats.json` with subject destinations,
   accepted formats, pack IDs, and empty-category visibility. Use this mapping
   for imports, folder browsing, category membership, and download navigation.
2. Provide global category counts from the catalog, independent of result filters
   and pagination. Library category controls use these counts to hide empty
   subjects and update after catalog maintenance/import/deletion.
3. After a successful UI pack download, refresh the catalog and offer a
   **View in [category]** action for populated mapped subjects. Index failures
   must be visible and retryable without downloading the pack again.

CLI downloads and direct filesystem copies retain their existing explicit
indexing workflow. Download setup-placeholder visibility is a separate feature:
those prompts are hidden when content exists; empty subject categories are hidden
when content does not exist.

Category buttons each have a matching line icon. The main Library category panel
keeps its heading outside a vertically scrollable, two-column button area capped
at five base rows. Additional populated subjects scroll within that area instead
of making the hero frame taller. Buttons remain reachable by keyboard and touch;
the compact Repos category strip scrolls horizontally.

## Relationship to installed packs

The receipt-backed [Installed packs view](content-library-indexing.md) supplements
these subjects. It counts documents and filters by pack membership; subject
categories continue to count indexed files by the existing folder/format rules.
Native v3 files under `knowledge/packs/` do not automatically populate a named
subject category. A pack title or topic does not create a new category.

Phase 3 adds durable pending/failed indexing recovery in Library and Downloads.
The deployment record below applies to the earlier subject-category update only;
the receipt-backed pack implementation and category icon/scrolling changes were
subsequently [deployed and validated locally](download-tab-deployment.md).

## Validation and safety

Use temporary fake-SSD fixtures to check subject classification, legacy aliases,
empty/populated counts, filter independence, folder scope, and retained format
category overlap. Check frontend typing/build and download refresh recovery.
Do not move source content, update the live catalog, download packs, or change
runtime settings as part of implementation validation.

## Implementation validation — 2026-11-25

- Backend disposable-fixture suite: 33 tests passed with system `python3`.
- Frontend TypeScript check and production build passed; output staged outside
  the live UI directory. Existing reader bundling and large-chunk warnings remain.
- Shared product contracts: 72 Python/TypeScript conformance vectors passed.
- The project Python environment lacks `httpx2`; the compatible system test
  environment was used without installing dependencies.
- Mocked browser download checks passed: completion and subject navigation,
  index failure/retry, failed download without indexing, and tab remount without
  duplicate indexing. All transfers and index jobs were synthetic.
- Mocked Library browser checks passed: populated/empty subjects, no-result
  search independence, maintenance revealing/hiding subjects, and import refresh.

## Local deployment — 2026-11-25

Rebuilt with `scripts/build_ui.py` using the verified offline toolchain and
existing local cache. Build proof: `/private/tmp/offlink-subject-category-build`.
Previous bundle: `runtime/category-update-backups/20261125-113306/dist`.
Restarted the existing loopback service at port 8011 with the existing isolated
Python runtime. Health returned `ready`; authenticated category inventory
returned all six subjects. Medical, Survival, and Books were populated; the
other three were hidden according to the existing catalog.
The served HTML matched the rebuilt bundle (SHA-256
`3fe485e929038cf225197e3b3ef9b859f321b32bdcf77ff2e59a9d4818f826b4`).
No content migration or live reindex was performed.

## Empty base categories

Base categories stay in Browse by category even when empty. Empty results use
the Library table with Name, Type, Size, Format, Source, and Readiness headings,
“No matching items”, the filter/indexing guidance, and “0 items shown” below.
This includes the dedicated Music and Repos workspaces; their import controls
remain available. Loading and failure states must not claim the library is empty.
Empty pack subject categories remain hidden from Browse by category.

Empty-state validation: TypeScript and the verified offline production build
passed. The synthetic browser fixture `check-empty-base-categories-browser.py`
checked all nine base categories for the six headings, empty guidance and zero
count, and confirmed empty pack subjects remain hidden. The live UI bundle was
rebuilt; the frontend-only change does not require restarting the backend.
