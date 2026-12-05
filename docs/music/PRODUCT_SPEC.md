# Music product and UX specification

See [Using Music](USER_GUIDE.md) for the current interface and [release acceptance](RELEASE_ACCEPTANCE.md) for verification against this specification.

## Outcome and scope

The user can add owned audio to the approved SSD library, browse and search its local metadata, play supported files, and continue listening while using other workspace views. Scanning and ordinary library operations never edit tags, move originals or delete source files. Core operation requires no internet.

P0 covers copy/import, incremental discovery, tags and artwork, Songs/Albums/Artists, metadata and global search, play/pause/seek/skip, queue, persistent controls, and drive-loss recovery. P1 completes Overview collections, playlists, favorites, recent listening, shuffle/repeat, saved playback state and opportunistic Media Session controls. P0 alone is not completion of the proposed alpha.

Deferred: mobile downloads/synchronization, LAN streaming, Navidrome, accounts, external metadata/artwork, transcoding, equalizer, crossfade, lyrics, tag editing and AI recommendations. Responsive rendering is in scope; mobile delivery is not.

## Navigation and layout

- Keep Home, Chat, Search, Library, Download and Settings as the primary navigation.
- Home → Listen opens Library → Music. The Music category opens its dedicated workspace rather than a second copy of the general file catalog.
- Within Music show Overview, Songs, Albums, Artists and Playlists. Preserve active filters, subview and scroll position during ordinary navigation where existing conventions permit.
- Keep source details, provenance, Locate and explicit Open in VLC available through item details/actions.
- Reuse shared components, Poppins/Lexend typography, theme tokens, focus treatments and responsive shell. Do not hardcode a separate cream-only theme.

| View | Required behavior |
|---|---|
| Overview | Recently played, recently added, favorites and Add music. Empty sections disappear or provide a useful explanation rather than fabricated recommendations. |
| Songs | Title, artist, album, duration and availability; local query/filter and validated sort; play, favorite and queue actions. Reuse table/card preferences where meaningful. |
| Albums | Artwork cards; detail shows album artist, provenance access and disc/track-ordered songs; Play album builds that ordered queue. |
| Artists | Artist list and detail with associated albums/tracks; support multiple credited artists. |
| Playlists | Create/rename, confirmed deletion of playlist only, repeated tracks, add/remove and deterministic reordering; Play playlist preserves saved order. |
| Queue drawer | Current item, upcoming items, remove/reorder, Play next and Add to queue; repeated tracks remain separate items. |

## Persistent player

Show a bottom dock once a track/queue is selected or restored. Include artwork, title/artist, previous/play-pause/next, elapsed/total time, seek, volume/mute, shuffle/repeat, favorite and queue controls. Title/artwork returns to the track's Music context. Reserve shell space for the dock; it must not overlap Chat input, reader controls, footers or modal actions.

At narrow widths show a mini-player with track identity, play/pause and an expand control. Expanded controls retain keyboard access and restore focus on dismissal. Never create a second audio element for the expanded view.

### Command semantics

- Selecting a title opens context; only an explicit Play action starts audio. Search navigation must not silently replace the queue.
- Play song replaces the queue with the selected song. Play album/playlist replaces it with that collection in defined order. Play next inserts after the active queue item; Add to queue appends. Label these actions distinctly.
- Previous restarts the active item after three seconds; otherwise moves to the previous item. Clamp seeking to known duration; disable it until usable duration is known.
- On ended, advance normally, repeat the active item for repeat-one, or wrap for repeat-all. Without repeat, stop at queue end.
- Shuffle establishes a stable traversal and previous-history sequence. Queue-item identity is independent of track identity; reordering must not restart the active item.
- Skip unavailable items with a bounded traversal; stop with an explanation if none are playable. Unsupported playback offers Open in VLC only when that action is available; never launch it automatically.
- Restore queue/position/settings without autoplay. Actual media events, including rejected play promises, determine visible play state.
- Media Session is an enhancement; ordinary controls remain complete without it.

## Import and search

Add music extends the existing Add files interaction. Copy into `knowledge/music/` by default; preserve originals and nested relative folder structure where supported. Show per-file outcomes, progress, cancellation and insufficient-space errors. Resolve collisions explicitly; never silently overwrite. Directly copied files become visible through an explicit scan.

Music search covers song, artist and album metadata. Global Search returns canonical music references with separate Open and Play actions. The same track must not appear as independent music/document identities. Audio bytes and music metadata must not be inserted into document bodies for Chat retrieval.

## Availability and recovery

Distinguish indexed metadata, available source, playable in this runtime and available VLC handoff. Extension recognition alone does not establish playback support.

| State | Experience |
|---|---|
| Loading/scanning | Bounded progress and cancel action; existing usable library remains accessible. |
| Empty | Add music and Scan library; explain the approved folder. Offer the bundled sample only when included with verified provenance. |
| Partial/failed scan | Preserve prior records; show counts and bounded actionable errors with retry. |
| Missing tags/artwork | Filename and explicit Unknown Artist/Album fallbacks; local placeholder art. Unknown numeric values stay unknown. |
| Unsupported/corrupt | Clear reason on the affected track; other tracks remain usable. |
| Drive unavailable | Preserve currently loaded metadata and queue, stop failed playback and explain reconnect/relaunch steps. Do not show an empty library. |
| Reconnected | Revalidate approved identity, reconcile availability and offer explicit Resume. Never autoplay or silently trust a replacement drive. |

Full library browsing after a cold start without the SSD is not promised: both existing stores reside on that drive. Drive loss must preserve in-memory UI state where possible without introducing a host-side catalog cache. See [recovery contract](ARCHITECTURE.md#drive-lifecycle).

## Privacy and accessibility

Keep favorites/history/playlists/queue server-side in existing SSD-local state, not browser durable storage. Provide Clear listening history; define retention/deletion behavior with the existing privacy contract before implementing history. Clearing listening history does not remove playlists or source files. Do not automatically apply chat retention rules to music.

All controls need accessible names, visible focus and keyboard operation. Queue/playlist reordering must have button/keyboard alternatives to drag. Do not capture playback shortcuts while typing. Announce scan progress at bounded intervals, not every file; avoid continuous time announcements. Verify contrast in supported themes, reduced motion, zoom and narrow layouts.

Count a play at most once per playback session after actual listening reaches min(30 seconds, half the known duration); seeking is not listening. For unknown duration use 30 seconds. Persist an idempotency key, document replay/session boundaries and test pause/resume and repeat behavior.
