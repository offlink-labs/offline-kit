# Local music metadata and delivery

The explicit Music scan reads files under `knowledge/music/` through pinned file descriptors. It hashes changed files, reads their metadata and leaves their contents untouched. SQLite schema version 3 migrates the previous music catalog in place. Browse results stay available during scans. A canceled or failed scan preserves the previous track list.

## Metadata on an offline Mac

The kit’s Python runtime and the tools shipped with macOS can identify PCM WAV, MP3, AAC in M4A or ADTS, FLAC, Vorbis and Opus. The scanner uses the standard library WAV reader, macOS `/usr/bin/afinfo`, and bounded local container readers. The native path reads common tags and embedded JPEG/PNG covers from ordinary ID3v2.3/v2.4 MP3, M4A and FLAC files. It also reads Vorbis and Opus comments. Tag layouts that the local tools cannot interpret fall back to filename, album folder and Unknown Artist. Estimated durations can include codec padding. A browser can still reject a codec or a damaged file when playback starts.

Installed FFmpeg tools are optional. The scanner can use `ffprobe` for metadata and `ffmpeg` for embedded cover extraction, including covers carried by an Ogg audio stream. The scanner looks on PATH and in the standard Homebrew binary directories. It starts no installer and fetches no remote metadata. FFmpeg is a separately installed executable with its own build license. No FFmpeg binary or Python metadata package ships with these changes.

The scan accepts embedded artwork first, then JPEG/PNG files named cover or folder in the album directory. It deduplicates cover bytes by SHA-256 in the derived SQLite catalog. The encoded limit is 2 MiB. Both dimensions must be at most 4,096 pixels and the image must have at most 12 million pixels. App routes expose a content ID. User-provided paths are never artwork URLs. Missing covers use a local placeholder.

## Catalog behavior

- A same-location rescan or a derived catalog rebuild resolves the durable identity in the product registry. The registry is flushed before the derived catalog transaction.
- Moving a source retains its track ID when the old path disappeared, the content hash occurs exactly once on each side, and the previously available file had the same filesystem inode. A copied file receives its own ID. Ambiguous moves retain separate identities and the scan reports a warning.
- Album identity combines the folder, normalized album title and album artist. Explicitly tagged disc subfolders under one release share an album. Album sequence uses disc number and track number, then title. The fallback artist is the first credited artist when no album artist tag is available.
- The music search index includes title, artist credits, album and album artist. It is separate from the document text index. List routes return up to 48 rows per page. The by-ID track route accepts up to 48 identifiers and omits unresolved ones. Missing files with retained catalog records remain available for lookup with their availability flag cleared.
- Audio responses support authenticated GET, HEAD and single-byte ranges with bounded 64 KiB chunks. Unchanged size and modification time are checked when the pinned file is opened. Protected MP4 sample entries and unsupported codecs do not stream through the music player.

## Reproduce the checks

Run these from the checkout root. The format fixtures are original, locally generated tones. FFmpeg is needed on the development machine to generate the fixtures. The kit-runtime check disables the optional FFmpeg tools for the entire scanning and delivery phase.

```sh
python3 -m unittest discover -s tests -p test_music_catalog.py -v
projects/offline-lab/.venv/bin/python tests/check_music_kit_runtime.py
python3 tests/measure_music_catalog.py
```

The installed kit interpreter exercised all seven fixture formats, authenticated catalog reads and partial audio responses. See the [native runtime results](evidence/native-runtime.json). The 10,000-row search and large-response checks used a synthetic catalog on the development host’s temporary filesystem. See the [performance results](evidence/catalog-performance.json). Browser decoding and target-machine acceptance are tracked separately in the [milestone ledger](MILESTONES.md).
