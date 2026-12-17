# Offline Kit

Keep a searchable library on an external drive. On an Apple Silicon Mac, you can open saved documents, listen to music, view downloaded maps and ask a local model about indexed passages.

## Start here

[Get started](GETTING_STARTED.md) covers new installations and prepared drives. For downloads, see [Alpha.5](docs/releases/v0.1.0-alpha.5.md). The [Alpha.4 notes](docs/releases/v0.1.0-alpha.4.md) cover the earlier release.

## What you can do

- Search and preview supported local files.
- Review and download optional content packs.
- Chat with a local Ollama model and see citations to retrieved local sources.
- Use the same SSD workspace for selected repositories, maps, and other supported reference material.

The exact formats, setup behavior, and limits are documented in the [technical guide](TECHNICAL_GUIDE.md).

## Important limits

- Initial setup needs an internet connection; offline use works only after you have provisioned the tools, models, and content you need.
- Some file formats require a separate reader on your Mac.
- The current setup path supports Apple Silicon and macOS 14 or later.
- Not every file format is searchable. Unsupported media may appear as filename or metadata only.
- Search and cited answers depend on the installed content and retrieval quality.
- The index can contain text from files you add. Keep the SSD encrypted and review the indexing and privacy notes before adding personal files.
- OFFLINE-KIT does not guarantee that external content is current, complete, or suitable for emergencies.

## Stop and eject safely

[Stop the app and safely remove the drive](GETTING_STARTED.md#safe-shutdown-and-removal).

## Documentation

- [Getting Started](GETTING_STARTED.md) — first setup and first offline use.
- [Technical guide](TECHNICAL_GUIDE.md) — architecture, commands, recovery, and project status.
- [Content packs](docs/CONTENT.md) — planning, receipt provenance, and indexing recovery.
- [Download a custom map for offline viewing](docs/maps/CUSTOM_AREAS.md)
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

### Embedded ebook reading (v1)

Offline Kit reads EPUB and MOBI files locally. PDFs open in Preview. Calibre can write bookmarks into an ebook, changing its checksum. Check your Calibre preferences before opening a file you need to preserve.

See [reader formats, annotations and handoffs](docs/ui/READER.md) and [app settings](docs/ui/APP_INTEGRATIONS.md).
