# M8 content audit scope decisions — 2026-11-15

The read-only inventory in [content-audit evidence](evidence/m8/content-audit.json)
covers all 11 registered sources. Nine files were present and locally matched
their catalog hashes. These scope decisions close inventory work for the M8
real-question set; they do not claim complete library readiness.

## Included question-evaluation set

The bounded M8 working set contains ten indexed files: five selected official
Python documentation pages, the stored FEMA emergency-supply list, and four
contiguous sections of the stored *Pride and Prejudice* text. Exact versions,
hashes, licenses and source URLs are recorded in
[working-set evidence](evidence/m8/working-set.json). The complete 772,386-byte
novel remains preserved; its whole-book catalog row is size-skipped under the
existing extraction cap, so evaluation uses the separately hashed front matter
and Chapters I–III.

## Explicit exclusions and limits

| Inventory item or gap | M8 scope decision |
| --- | --- |
| Python 3.12 HTML archive is absent | Excluded. The selected official pages used by the bounded question set are already staged and indexed; no archive acquisition is needed for this evaluation. |
| Geofabrik Portugal PBF is absent | Excluded from Chat and text-search evaluation. It is map data for the separate GIS workflow, not a missing searchable document. |
| WHO Basic Emergency Care PDF is present but size-skipped | Excluded from answer acceptance. No medical advice/currentness claim is evaluated. |
| OSM PBF and ZIM assets are metadata-only in SQLite | Excluded from Chat passage targets; their GIS and native Kiwix workflows remain separate. |
| Five raw-map records lack download-state hashes and no source has a publisher digest | The catalog's local SHA-256 values identify local bytes only. No publisher authenticity or upstream freshness is claimed; maps are outside this Chat evaluation. |
| `published_at` and `verified_at` are unknown for the selected source records | No currentness claim is accepted from these editions. Cases ask what the stored edition says; current medical/travel questions must decline or be handled by their separate freshness requirements. No source dates were advanced. |
| FEMA list reuse terms are not independently re-reviewed here | The evaluation describes the stored page only. It makes no broader redistribution or current preparedness claim. |

No new downloads, source-date changes, catalog rewrites or original-file
changes were made for these decisions. Local integrity checks are kept distinct
from license review, publisher authenticity and currentness.
