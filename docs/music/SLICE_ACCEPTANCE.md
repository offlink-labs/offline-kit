# First Music vertical slice acceptance

Historical first-slice record. The [release acceptance record](RELEASE_ACCEPTANCE.md) tracks subsequent implementation and current open gates.

Date: 2026-11-25. This is a working PCM WAV vertical slice, not completion of MUSIC-02–08 or full alpha release approval.

## Implemented experience

Home → Listen and Library → Music open the new music workspace. Add music uses the existing safe-copy interaction, then starts an explicit music scan. Songs, folder-grouped Albums and an Unknown Artist fallback are available. Search displays canonical music results with distinct open/play actions. One persistent player supports pause/resume, seek, volume, previous/next and a queue with duplicate entries, remove and keyboard-operable reorder. Playback remains active when other views replace the Music view.

The approved UI components and tokens are used; the removed explanatory strip is absent. Artwork placeholders reflect actual metadata availability, not the illustrative mockup's album art. Overview, playlists, favorites and shuffle/repeat are intentionally absent until functional.

## Checks executed

| Check | Observed result |
|---|---|
| Baseline full suite | 607 tests; two failures and three errors recorded in [discovery](DISCOVERY.md). |
| Baseline shell/read-only planning | `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`: passed. |
| TypeScript | `../scripts/ui-build-tools/node node_modules/typescript/bin/tsc --noEmit` from `frontend/`: passed. |
| Offline production build | `make ui-build`: passed through the verified restricted build workflow. Existing large Maps chunk warning remains. |
| Focused API/integrity tests | `python3 -m unittest discover -s tests -p test_music.py -v`: nine tests passed. |
| Final full regression | `python3 -m unittest discover -s tests -v`: 616 tests; same two failures and three errors as baseline, no new failures. |
| Browser acceptance | `python3 tests/ui/check_music_browser.py` against `python3 tests/ui/music_fixture.py`: passed in installed headless Chromium. Non-loopback application requests were blocked; none were observed. |
| Whitespace | `git diff --check`: passed. |

API checks cover copy/no-overwrite, source bytes unchanged, scan/search, actual audio response bytes, GET/HEAD/single/open-ended/suffix ranges, invalid/multi-range rejection, authentication/origin/CSRF, missing/corrupt/unsupported files, escaping symlink and loop exclusion, changed-file rejection, canceled/inaccessible-root preservation, missing-file availability, concurrent scan rejection, unsafe catalog rejection, derived-catalog rebuild, simulated different mount path, replay after identity-write interruption, bridge identity interoperability, canonical global results and preserved generic Library file actions.

Browser checks import an original 30-second generated PCM tone, find it through global Search, explicitly play it, observe advancing media time, seek to eight seconds, and navigate Search → Chat → Library. The same audio DOM node survives navigation. Checks also cover duplicate queue entries, 390-pixel layout without horizontal overflow, expanded narrow controls, pause and reload without autoplay. This verifies browser decoding/time progression, not an audible speaker check. Fixtures do not contain commercial recordings.

## Evidence

- Desktop implementation screenshot
- Narrow implementation screenshot
- [Machine-readable browser result](evidence/browser-results.json)
- [Approved design concept](design/README.md)

## Open gates and deliberate limits

- Only PCM WAV has in-app playback enabled. MP3/AAC/FLAC and other codecs, tag parsing and artwork extraction need their own parser/runtime fixtures and compatibility evidence.
- No persistent playback state, playlists, favorites or listening history yet. Reload discards the session queue. A cold start without the SSD cannot browse the full library.
- File selection imports individual files; folder-picker import, richer progress and per-file retry UI remain. Directly copied nested music folders are scanned.
- Album grouping uses folder fallback. Collections are paginated; album playback explicitly plays loaded songs, not an implied complete album beyond the loaded page.
- Rename inference remains deferred. Existing IDs survive the tested same-relative-path rebuild/remount scenarios; old-path renames become unavailable plus a new entry.
- Recovery selects reconnect/relaunch rather than automatic mount rebinding. The different-path test uses a renamed temporary fixture root; physical SSD removal/remount and replacement-drive acceptance remain unverified.
- Network-request interception is not a hardware network-disconnection test. Target-Mac audible output, Safari/other runtime compatibility, screen-reader acceptance, 10,000-file performance and large-file peak-memory measurement remain open.
- The pre-existing regression failures remain unresolved. The initial acceptance run preceded the Library integration commit.

## Local use

Build with `make ui-build` and use the existing documented UI launcher. Open Library → Music, choose Add music and select a PCM WAV file, or copy owned audio into `knowledge/music/` and choose Scan library. Songs shows the indexed duration and offers Open in VLC for indexed tracks. Browse music files opens the usual Library table and filters. After adding a new file, refresh the file index to enable its catalog handoff. After drive loss, reconnect the same SSD, relaunch the service through the normal launcher, scan as needed and explicitly select/play a song. Do not bypass mount-identity errors.


## Library integration check

On November 25, a temporary authenticated localhost instance served the updated UI against the SSD library. Displayed durations matched independent ffprobe readings for all 33 songs and the four-second movie. The Music row for Animal and the Movies detail for m1-motion.mp4 both launched VLC. VLC held the expected files and its read position advanced for each. Ten Music API tests passed against the staged source snapshot, including the regression for stale catalog metadata.
