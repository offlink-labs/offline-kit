# Find and read your saved files

[Open your prepared kit](../../GETTING_STARTED.md#5-open-the-app). In **Search**, enter a phrase you remember, open a result and check the passage. Keep the drive connected. A listed filename can be available even when its text cannot be searched.

## First search

Copy a permitted text or Markdown file into the kit’s `knowledge/` folder. From the provisioned kit folder, update the index and check it.

```sh
make index
make index-stats
make search Q='Python'
```

Substitute a word from your file. `make sync-local` indexes local changes. `make sync` can also update registered repositories online.

## Search the web

While connected, enter a query in **Search** and select **Search the web**. This
opens Google in a new tab and sends the entered query to Google. The button is
shown when the app reports an online connection and is disabled for an empty
query. It needs internet access; the connection indicator alone cannot guarantee
that Google is reachable.

Typing or running a local search does not select this external action. Review the
query before sending it, especially if it contains private text. Return to the kit
tab to continue searching saved files. See [network and privacy boundaries](../privacy.md#offline-does-not-mean-no-network-ever).

## Text extraction coverage

| Source | Search coverage |
| --- | --- |
| Text, Markdown and HTML | Extracted text within size limits |
| Safe text members inside ZIP files | Bounded extraction |
| Unencrypted PDF with local pypdf support | Extractable text and page markers |
| ZIM, maps, video and unsupported binaries | Filename or metadata |
| Encrypted, damaged or oversized files | Limited or skipped |

Scanned PDFs need separate text recognition. Search inside an open ebook is separate from catalog indexing. See [book reading](#read-a-book) and [missing results](../troubleshooting.md#catalog-recovery).

## Acquire content carefully

While online, open **Download** and review sources, licenses, editions and storage requirements before confirming a pack. For a Builder selection, choose **Import library**, preview the file and confirm only the packs you want. Keep Download open. Preview the same file again to skip verified packs and retry unfinished work.

For command-line installation, review the plan first.

```sh
make content-list
make content-plan PROFILE=starter
make content-install PROFILE=starter
make content-verify PROFILE=starter
make index
```

Installed passages can carry receipt and document attribution. Catalog descriptions and uninstalled pack matches describe possible sources. They cannot establish evidence for a content answer.

## Browse the Knowledge Index

Open **Library → Knowledge Index**. Search by name, provider, topic or format. Combine subject, access and library filters. Expand **Provider details** to inspect the research date and source. Provider links need internet access.

For an offline update, obtain a newer directory ZIP and its trusted SHA-256. In **Update catalog**, select the ZIP, compare the displayed digest, then choose **Install version**. Check the version and library count afterward. The ZIP manifest checks integrity; it is not a publisher signature. The directory version uses major.minor.patch. An older or same version cannot replace a valid active directory. A failed update keeps the previous copy. Corrupt saved data falls back to the bundled directory with a warning. This updates directory metadata only. Keep the ZIP for recovery.

## Read a book

For EPUB or MOBI up to 32 MiB, choose **Read book** in Library or Search. **Continue reading** returns to a saved position. Use contents, chapter navigation, Page Up/Page Down or arrow keys, book search and bookmarks. Appearance controls include font size, line spacing, reading width, light/sepia/dark themes and pages/scroll layout. Narrow screens use drawers. Book search shows up to 100 matches, and each book supports up to 100 bookmarks.

Escape inside the book moves focus to the controls. Escape from the controls closes the reader. Wait for saved progress before leaving. If saving fails, retry or explicitly close without saving.

The built-in reader leaves the source unchanged. Progress and appearance are saved on the drive and follow memory retention, independently of conversation auto-save. Moving or replacing the book starts a fresh reading position. Abrupt shutdown can lose the latest change.

PDFs open in Preview. For ZIM content, use Kiwix. Calibre is an external ebook option, though protected or damaged books may still fail. Use **More**, the error screen or **Show in Finder** when the built-in reader cannot open a book. Protected, damaged or oversized books may still fail in an external reader. See [app handoffs](../ui/APP_INTEGRATIONS.md).

## Browse or copy a repository

Open **Library → Repos** for repositories in `knowledge/repos/`. **See more** includes `repositories/` and `projects/`. Select a repository to browse its files without refreshing the catalog.

**Find on this computer** scans the entered folder on the Mac running the kit. Scans skip dependencies, caches, hidden folders and macOS Library. Limits are five seconds, eight levels, 20,000 directories and 500 repositories. Narrow the folder when results are incomplete. A discovery token expires after 30 minutes or another scan; scan again before copying if it expires. **Copy to SSD** preserves Git history, uncommitted and ignored files, including possible secrets. Keep the source idle and review it before copying. Existing destinations are kept. Copies go to `knowledge/repos/<chosen-name>` and are limited to 2 GB, 100,000 entries and a 64 MiB free-space reserve. Ordinary failure cleans up only the new destination.

Linked worktrees, symbolic links and external Git object storage are rejected. An interrupted copy can leave a `.copy-in-progress` folder hidden from browsing and indexing. Preserve it for recovery. Refresh the catalog to search the copied text. Copying does not execute repository code or synchronize it with a remote.

## Poor or missing results

Check the mounted drive, file format and indexing result. A new index date does not make an old source current. Inspect the edition and passage. If you need a cited answer, follow [local Chat](../ai/local-chat.md). Review [privacy](../privacy.md) before indexing sensitive files.

## Pack discovery and AI provenance

Pack and Knowledge Index matches are discovery metadata. For a claim about a document, open the installed passage and check its source. See the [technical provenance record](content-ai-provenance.md).

## Specialist contracts and checks

The [directory contract](knowledge-index.reference.md) records update/API limits.
The [reader contract](../ui/READER.reference.md) covers isolation, saved state and
dated browser evidence. The [repository contract](../ui/REPOSITORIES.reference.md)
records copy and preview boundaries. [Specialist checks](../testing.md#check-directory-updates)
cover an isolated directory update; use synthetic files for app and repository tests.
