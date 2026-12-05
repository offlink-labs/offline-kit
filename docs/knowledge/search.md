# Search and index your offline library

Offline Kit uses a **local SQLite/FTS5 catalog** over eligible files on the SSD. The Library can display entries that are **not fully text-searchable**; do not confuse presence in the catalog with availability to RAG.

## First search

After installing approved content or adding your own permitted files:

~~~bash
make index
make index-stats
make search Q='Python'
~~~

Search is offline for already indexed content. `make sync-local` performs incremental local indexing; `make sync` can additionally update registered repositories using the network when reachable.

## Text extraction coverage

| File type | Search behavior |
| --- | --- |
| Plaintext / Markdown / HTML | Bounded text extraction |
| Supported safe text files inside ZIP | Bounded text extraction; not arbitrary executable archive contents |
| Unencrypted PDFs with `pypdf` locally installed | Extractable text with page markers; no generic OCR claim |
| ZIM/Kiwix archives | Metadata/filename in catalog; native Kiwix tools handle full content |
| OSM map files, videos and unsupported binaries | Metadata/filename only |
| Malformed, encrypted, oversized or excluded sources | Reported as skipped or limited |

**Adding a file is not equal to vectorizing it.** The default semantic adapter is disabled. File-to-vector work requires optional local embedding assets, explicit build and catalog synchronization.

## Acquire content carefully

~~~bash
make content-list
make content-plan PROFILE=starter
# Online and opt-in; review the plan first:
make content-install PROFILE=starter
make content-verify PROFILE=starter
make index
~~~

All downloads should have a source, license, edition, byte ceiling and verification record. A **locally recorded SHA-256** detects local corruption but does not establish publisher authenticity unless compared against a trusted publisher digest. Index dates are not publisher verification dates.

Avoid adding secrets or sensitive files. Filename/path exclusion is not a guarantee against credentials embedded in ordinary text. Downloaded repositories and documents are **data, not instructions to execute**.

## Poor or missing results

Check that the SSD is mounted, content actually exists, indexing completed, and the file format is supported. A binary may be listed without an extractable passage. If a source is outdated, inspect edition and publication/verification dates; a new `indexed_at` timestamp cannot make it current.

See [RAG and citations](../ai/rag.md), [content pipeline](../CONTENT.md) and [troubleshooting](../troubleshooting.md).

## Pack discovery and AI provenance

The [phase-4 implementation](content-ai-provenance.md), pending deployment, adds a
separate **Pack metadata matches** section to Search. It can find uninstalled
content by catalog metadata, but a summary is not local passage evidence. Installed
AI passages carry frozen receipt/document attribution. `ai.py ask 'catalog: ...'`
performs an explicit metadata lookup; ordinary `ask` questions still require
eligible indexed text. See the phase-4 notes for migration and validation limits.
