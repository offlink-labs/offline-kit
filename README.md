# OFFLINE-KIT

**What you need online taken offline.**

OFFLINE-KIT is a portable, offline-first workspace for work, play, and private AI. We connect to several open-source services to allow you to take 80% of your online needs offline.

OFFLINE-KIT runs on Apple Silicon Macs and keeps its working files, local models, and selected library content on an external SSD or USB. Open its local browser app to search your library, complete work, and chat with a local LLM. You can:
- Read: read documents, books, and e-publications
- Listen: listen to music in Offline Kit's music browser
- Watch: watch movies and videos with VLC
- Explore: download and view maps wherever you are
- Code: program agentically with VSCode and OpenCode
- Play: play old-school video games, such as Nintendo
- Work: create documents, spreadsheets, and presentations in Microsoft, Office Libre, and OnlyOffice

> **Alpha:** Features and supported content are still evolving. The first-use path currently targets Apple Silicon Macs running macOS 14 or later. Read the setup guide and test your own content before relying on it offline.

## Start here

Follow the [Getting Started guide](GETTING_STARTED.md) to prepare an SSD, install the local runtime, open the app, and try it without internet.

The short version:

1. Download and verify the prepared [alpha.3 archive](https://github.com/offlink-labs/offline-kit/releases/tag/v0.1.0-alpha.3). Move the extracted `offline-kit` folder to an empty location on the APFS drive.
2. In Terminal, type `cd` followed by a space, drag that folder into Terminal and press Return.
3. Review the setup plan with `bash bootstrap.sh plan`.
4. Run `bash bootstrap.sh setup-online` while connected to the internet.
5. Start the app with `bash scripts/serve_ui_offline.sh`. Open the printed address on the same Mac. The app opens directly.
6. Disconnect Wi-Fi and Ethernet. Search for **Moonberry Express** and open **Start Here**. Setup already indexed the ticket.

Setup installs missing host tools only after its prompts, stores models and runtime data on the SSD, and downloads two local models. Optional reference packs are reviewed and installed separately. The app runs on your Mac at a loopback address; it does not publish your library to a hosted service.

## What you can do

- Search and preview supported local files.
- Review and download optional content packs.
- Chat with a local Ollama model and see citations to retrieved local sources.
- Use the same SSD workspace for selected repositories, maps, and other supported reference material.

The exact formats, setup behavior, and limits are documented in the [technical guide](TECHNICAL_GUIDE.md).

## Important limits

- Initial setup needs an internet connection; offline use works only after you have provisioned the tools, models, and content you need.
- We recommend installing certain open-source software. This software allows you to work more effectively offline.
- The current setup path supports Apple Silicon and macOS 14 or later.
- Not every file format is searchable. Unsupported media may appear as filename or metadata only.
- Search and cited answers depend on the installed content and retrieval quality.
- The index can contain text from files you add. Keep the SSD encrypted and review the indexing and privacy notes before adding personal files.
- OFFLINE-KIT does not guarantee that external content is current, complete, or suitable for emergencies.

## Stop and eject safely

Press **Ctrl-C** in the app's Terminal window, then run:

```sh
cd ~
bash /Volumes/OFFLINE-KIT/offline-kit/scripts/eject_offline.sh
```

Wait for **Safe to unplug** before removing the SSD.

## Documentation

- [Getting Started](GETTING_STARTED.md) — first setup and first offline use.
- [Technical guide](TECHNICAL_GUIDE.md) — architecture, commands, recovery, and project status.
- [Content packs](docs/CONTENT.md) — planning, receipt provenance, and indexing recovery.
- [Maps roadmap](docs/maps/README.md)
- [Mobile planning](docs/mobile/README.md)
- [Product acceptance package](docs/product/README.md)

## License

Original OFFLINE-KIT code is licensed under [AGPL-3.0-only](LICENSE). Third-party code, fonts, models, tools, and downloaded content retain their own terms; see [third-party notices](THIRD_PARTY_NOTICES.md).

## Guides

- [Documentation index](docs/README.md)
- [Local chat](docs/ai/local-chat.md), [models](docs/ai/models.md), and [source-grounded answers](docs/ai/rag.md)
- [Search coverage](docs/knowledge/search.md), [privacy](docs/privacy.md), and [troubleshooting](docs/troubleshooting.md)
- [Contributing](CONTRIBUTING.md) and [public-alpha documentation gates](docs/PUBLIC_ALPHA_DOCS.md)

UI Chat answers questions supported by eligible indexed sources. Start with Search,
then ask about a matching passage. For ordinary model chat without catalog retrieval,
use `make chat` on a provisioned developer setup.

### Embedded ebook reading (v1)

Library and Search can open EPUB/MOBI books in OFFLINK with contents, search,
bookmarks, resume and reading appearance controls. PDFs open in Preview;
Calibre remains the ebook fallback. All reader assets are local and original
ebooks stay unchanged. See [reader behavior and validation](docs/ui/READER.md).

Docs and Read offer external **Open in Calibre** handoffs for EPUB/MOBI and
**Open in Preview** for PDF. Missing Calibre shows **Set up Calibre**, an explicit
online download link, installation guidance, and **Check again**. Install Calibre
in Applications; custom Settings → Apps paths must point to
`calibre.app/Contents/ebook-viewer.app`. Files open directly from the SSD without
importing them into Calibre’s library. Reader annotations may modify files; to
preserve EPUB checksums, disable saving bookmarks inside the ebook in Calibre.
