# Knowledge Index update contract

[Browse or update the directory](search.md#browse-the-knowledge-index) using the
maintained procedure. Directory metadata describes possible sources; it does not
establish installed content, distribution rights or eligible Chat evidence.

The recorded 1.0.0 bundled directory contains 50 public profiles and 12 subjects.

## Updating from an offline transfer

The installed state contains only validated directory JSON and its digest at
`metadata/knowledge-index/current.json`. The update never extracts files, opens
the supplied SQLite database, downloads publisher content, replaces the pack
registry, changes receipts or writes the search database. The bundled snapshot
ships as Python data. Failure retains the previous valid copy; corrupt saved state
falls back to the bundle with a warning. A valid active version cannot be replaced
by the same or an older version.

## Local API

- `GET /api/knowledge-index` returns directory schema 1 with an additional origin field (bundled, installed or recovery).
- `POST /api/knowledge-index/preview` accepts a raw ZIP and returns version, date, count, SHA-256 and whether the release is newer.
- `POST /api/knowledge-index/apply` revalidates the ZIP and requires the same digest in `X-Catalog-SHA256`. Both POST routes require the app's same-origin session and CSRF token.

Limits are 16 MiB uploaded, 64 MiB expanded, 8 MiB per JSON input, 10,000 profiles and 10,008 archive entries. Only stored or deflated files are accepted. Publication metadata must contain public fields and HTTPS provider links. Editorial records and discovery candidates do not belong in releases.

## Compatibility checks

[Run directory-update checks](../testing.md#check-directory-updates) using synthetic exports and a temporary workspace.
