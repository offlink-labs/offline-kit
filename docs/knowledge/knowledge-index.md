# Offlink Knowledge Index in Offline Kit

Open **Library → Knowledge Index** to browse the 50 public profiles and 12 subjects bundled with the 1.0.0 directory. Search names, providers, topics or formats. Combine subject, access method and library type filters. Expand **Provider details** for the research date, provider address and editorial status. A provider link opens a separate online tab only when selected.

The main **Search** view shows matching profiles in a separate expandable section. Metadata describes possible sources. It does not indicate that any publisher content is installed, licensed or available for chat citations.

## Updating from an offline transfer

1. Obtain a newer Offlink Knowledge Index M5 distribution ZIP and its SHA-256 through a trusted channel. The version format is major.minor.patch.
2. In **Library → Knowledge Index → Update catalog**, choose the ZIP. The local server reads it without contacting a publisher or the administration dashboard.
3. Check the version and library count. Compare the displayed whole-file SHA-256 against the trusted digest before choosing **Install version**. The ZIP manifest checks file integrity but is not a signature.
4. Reopen the view to see the installed version. A same-version or older release cannot replace a valid active catalog. A failed update leaves the previous active copy in place. If saved data becomes corrupt, the view falls back to the bundled catalog and displays a warning.

The app stores only the validated directory JSON and its digest in the workspace at `metadata/knowledge-index/current.json`. It never extracts files, opens the supplied SQLite database, downloads provider content, replaces `config/library-packs.json`, changes receipts or writes the search database. Keep the original ZIP for restoration. The bundled snapshot ships as Python data so the adjacent SSD launcher can use it without a separate resource installation.

## Local API

- `GET /api/knowledge-index` returns directory schema 1 with an additional origin field (bundled, installed or recovery).
- `POST /api/knowledge-index/preview` accepts a raw ZIP and returns version, date, count, SHA-256 and whether the release is newer.
- `POST /api/knowledge-index/apply` revalidates the ZIP and requires the same digest in `X-Catalog-SHA256`. Both POST routes require the app's same-origin session and CSRF token.

Limits are 16 MiB uploaded, 64 MiB expanded, 8 MiB per JSON input, 10,000 profiles and 10,008 archive entries. Only stored or deflated files are accepted. Publication metadata must contain public fields and HTTPS provider links. Editorial records and discovery candidates do not belong in releases.

## Compatibility checks

Run `python3 -m unittest discover -s tests -p test_knowledge_index.py -v` with the web dependencies. For a browser check, use a temporary workspace, deny non-loopback requests, search for Kiwix, change filters, preview the current ZIP and apply a newer test export. Reload, confirm persistence, then use main Search to find Kiwix. Keep test releases separate from production.
