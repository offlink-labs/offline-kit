# Music release acceptance

The local candidate includes the Music catalog, player, five browsing views, personal library and VLC integration. Development checks used an Apple M5 MacBook Air with 24 GB of RAM running macOS 26.4.1. The user deferred the 8 GB M1 MacBook Air run until that machine becomes available.

## Development results

| Check | Result |
|---|---|
| Metadata and search | The kit interpreter read seven locally generated format fixtures with optional FFmpeg disabled. All source checksums matched. The first search of a 10,000-row fixture took 3.78 ms and warm search p95 was 2.08 ms over 100 requests. OS caches were uncontrolled. [Runtime results](evidence/native-runtime.json), [catalog measurements](evidence/catalog-performance.json) |
| Scan and delivery | Scanning 33 fixtures took 594 ms, with 4 ms for the unchanged rescan. A 128 MiB WAV streamed in chunks of at most 64 KiB with a matching SHA-256. [Measurements and method](evidence/catalog-performance.json) |
| Format playback | Safari 26.4 and Chromium 151 each started and sought through MP3, AAC in M4A, AAC in ADTS, FLAC, PCM WAV, Vorbis and Opus. All 42 runs passed. The maximum start time was 293 ms in Safari and 110.4 ms in Chromium. [Codec evidence and methods](evidence/CODECS.md) |
| Browser interaction | All five views were exercised. A 10,000-song catalog rendered at most 24 song rows. Across 29 measured actions, each issued one Music API request. First render took 48.2 ms, search p95 was 30.3 ms and pagination p95 was 49.1 ms. [UI results](evidence/ui-acceptance.json) |
| Playback and restoration | Chromium played, sought and retained the audio element through Chat, Search, the reader and Maps. Transport checks exercised shuffle, repeat, duplicate entries, mute and restoring a paused queue. [Reproducible transport check](../../tests/ui/check_music_transport.py) |
| Accessibility | Keyboard navigation, dialog focus return, 390-pixel reflow, 200% zoom and text sizing, reduced motion and sampled theme contrast passed in Chromium. The lowest measured text contrast was 7.24 to 1. [UI results](evidence/ui-acceptance.json) |
| Import, identity and privacy | Tests cover folder imports, space errors, cancellation, no-overwrite copying, identity replay, backup restoration, stale writes, history retention and deletion. The included three-second welcome WAV is an original CC0 recording. [Sample provenance](WELCOME_SAMPLE.md), [privacy behavior](USER_GUIDE.md#playlists-favorites-and-privacy) |

## Native volume recovery on the M5

The macOS test detached a disposable HFS+ disk image while the Music UI had a queue loaded. A different image mounted at the original path received the same device and inode numbers. Checking the filesystem volume UUID prevented both reads and writes to that replacement. The old service returned HTTP 503 and left the replacement volume untouched.

When the original image was mounted elsewhere and the service relaunched, the library ID, track ID, favorite, playlist entries, queue, source checksum and position matched. The player restored paused at 4.0 seconds and advanced on explicit resume. Both test images were detached afterward. The working SSD stayed mounted throughout. [Remount evidence](evidence/remount.json)

## Live SSD Library

The clean production bundle for `136e0fc` ran against the actual SSD on a temporary loopback port with the kit’s Python 3.12.16 and Chromium 151.0.7922.34. Across two Music pages, all 33 displayed track times matched independently rounded ffprobe durations. The Movies file table also matched the four-second movie. There were zero off-host requests and zero JavaScript page errors.

Using **Open in VLC** in the Library returned HTTP 200 for both files. VLC’s open descriptor for *Animal* (4:23) advanced from byte 639,126 to 779,610. Its descriptor for `m1-motion.mp4` (0:04) advanced from byte 35,301 to 44,370. These observations establish that VLC opened and read both selected SSD files during playback. Audible output still requires an operator check. [Live SSD results](evidence/ssd-library.json)

## Build and regression

An initial live migration returned a transient SQLite I/O error. The service now serializes schema setup for simultaneous requests. Eight concurrent first-open requests exercised the migration once, and the final live check passed. The exact source of the initial I/O error was not reproduced.

The offline guarded production build passed for source commit `136e0fc`. Its clean source archive passed all 601 regression tests in 42.591 seconds with the kit’s staged pypdf 7.1.0. The release CI runner also passed all 601 tests in 43.735 seconds using kit Python 3.12.16 with zero skips. Shell syntax, the installation plan and the starter content plan also passed. On the shared checkout, which includes concurrent work from the other branches, all 637 tests passed in 77.442 seconds.

## Reproduce using generated media

Run these commands from a clean checkout with the project's offline build cache and browser test dependencies available. The catalog runtime and codec fixture checks require FFmpeg on the test host to generate the source recordings.

```sh
bash -n bootstrap.sh
make plan
make content-plan PROFILE=starter
python3 -m unittest discover -s tests -v
make ui-build
python3 tests/ui/check_music_transport.py --dist frontend/dist
python3 tests/ui/check_music_remount.py --dist frontend/dist
MUSIC_DIST="$PWD/frontend/dist" python3 tests/ui/check_music_views_browser.py
MUSIC_DIST="$PWD/frontend/dist" python3 tests/ui/measure_music_browse.py
python3 tests/measure_music_catalog.py
projects/offline-lab/.venv/bin/python tests/check_music_kit_runtime.py
```

## Remaining target-device run

1. On the 8 GB M1 MacBook Air, record the OS, browser version, SSD and available memory. Start the installed kit cold with networking disabled. Add the welcome sample, scan, search, play and seek. Record elapsed start time for each supported format, audible output and any non-loopback requests.
2. Use VoiceOver and the keyboard to open a song, queue it twice, move an entry, open and dismiss its menu and return focus. Record the announced song, state and focus target.
3. With a disposable test library on external media, save a queue and allow its checkpoint to finish. Exercise drive loss, reconnect the original library at another mount path, relaunch and confirm the track IDs, queue, favorites and position. Verify the player waits for an explicit resume. Check that a different volume cannot serve the previously selected audio. Use an expendable copy for drive-loss testing.
4. Record the target-device results alongside the development measurements. A result for each supported codec, hardware network isolation, audible playback and physical drive recovery is required to close MUSIC-08.
