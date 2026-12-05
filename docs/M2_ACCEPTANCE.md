# M2 acceptance evidence

Recorded 2026-11-15. M2's incremental catalog and extraction acceptance checks
passed in temporary fixtures. No catalog or library data in the checkout was
created or changed during this validation.

## Acceptance results

- **Incremental adds, edits, renames and deletes:** passed. Search follows a
  renamed path, removes the old path, returns no stale result after deletion,
  and a repeated unchanged scan reports the file as unchanged.
- **Transactional recovery:** passed. A simulated file read error rolls back
  the scan; the previously committed catalog remains searchable.
- **PDF extraction and page citations:** passed with both a mocked parser unit
  fixture and a real two-page synthetic PDF. The actual PDF was parsed using
  the locally staged `pypdf`; a search for `Designed Apple` returned
  `knowledge/kit-guide.pdf` with location `1`. This test used a temporary
  catalog and made no network request.
- **Encrypted PDFs and unsupported inputs:** passed. Encrypted PDFs receive
  `pdf_encrypted`; unsupported and oversized inputs retain explicit parse
  statuses instead of being reported as indexed text.
- **Archive safety:** passed. Safe ZIP text is searchable with its member
  locator; zip-slip paths and archives exceeding the member limit fail closed.
  Secret-named archive members and generated dependency directories are
  omitted. Corrupt archives are reported safely.
- **Search and metadata:** passed. Phrase/token search returns snippets;
  JSON output includes paths, provenance URL, license, parse status, and
  matching page/archive locations. Source/type/date filters, deduplication,
  metadata fields and hash verification are covered by fixture tests.
- **Local-only behavior:** passed. A test patches socket creation and process
  launch APIs to fail; indexing, searching and verification still pass.

## Verification runs

- `python3 -m unittest tests.test_index -v`: **20/20 passed**.
- Real-PDF temporary-catalog check: **passed**; two pages parsed and a page-1
  search citation returned.
- `PYTHONPATH=/Volumes/OFFLINE-KIT/offline-kit/python/index-tools python3 -m unittest discover -s tests -v`:
  **482 tests run; six errors**. The six failures are unrelated HTTP fixture
  tests that cannot bind a loopback server in this sandbox (`PermissionError:
  Operation not permitted`). M2's focused suite passed independently.

The `make index`, `make index-verify`, `make index-stats`, and `make search`
targets are present in the Makefile and delegate to the corresponding local
index commands. Validation used isolated temporary catalogs to avoid touching
the checkout's catalog or user library.
