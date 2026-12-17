# Play music from your drive

Open **Library → Music**, or select **Listen** on Home. Before leaving, disconnect internet access and play a track you expect to use. Music reads the collection under `knowledge/music/` on the SSD. Movies have their own Library category and folder, `knowledge/movies/`.

## Add music

Choose **Add music** at the right end of the Music view tabs to copy selected audio files. Imports keep the source files and show the outcome for each copy. A filename conflict leaves the existing file in place. Rename the incoming copy or organize it in a separate folder, then retry. You can also copy folders directly into `knowledge/music/` on the SSD.

Music scans the collection when you open the view and after an import. You can cancel a scan and keep using the previous catalog. Once the scan finishes, **Locate in Finder** and **Open in VLC** use the song’s stable Music identity. Refresh the general file index if you also want catalog provenance and a row in the file table.

## Find an album or song

**Overview** shows recent additions, favorites and listening history when available. Search in **Songs**, **Albums** or **Artists** to find a recording by its local tags. Sort Songs by title, artist, album or date added. Select an artist to browse their albums and songs. Select an album to see its disc and track order. A song title opens its details, including duration, format and available file information. Search in the main navigation also offers a separate **Play** action for song results.

The Library file table shows each file’s duration under **Time**. From the Music view, **Open in VLC** sends an available track directly to the configured Mac app, including newly scanned files. Check **Library → Apps** if VLC is missing.

## Play and queue

Select **Play** for a song, **Play album** or **Play playlist**. The bottom player continues across workspace views. Use its seek bar, volume, mute, shuffle and repeat controls. Previous restarts the current song after three seconds, or moves to the preceding song near the start. Expand the compact player on a narrow screen to see the additional controls.

Use a song’s **•••** menu for **Play next** or **Add to queue**. Open **Queue** to move or remove individual entries, including repeated songs. Shuffle preserves the traversal order until you turn it off. Repeat cycles through off, all and one. The queue and each playlist hold up to 1,000 entries.

The supported scan formats include PCM WAV, MP3, AAC in M4A or ADTS, FLAC, Ogg Vorbis and Opus. In-app playback depends on the browser’s decoder and the actual file. Music explains unavailable or unsupported tracks and can hand eligible files to VLC. Protected recordings require their authorized player.

## Playlists, favorites and privacy

In **Playlists**, enter a name and select **Create playlist**. From a song’s **•••** menu, choose **Add to playlist**, then an existing playlist or a new name. You can add the same song several times, move entries with the arrow buttons, rename a playlist and confirm its deletion. Removing a playlist entry or deleting a playlist keeps the song on the SSD.

Choose **Add to favorites** in the song menu, or the heart on the current player. Favorites and playlists live in the SSD’s UI database. Listening history and playback checkpoints follow **Settings → Auto-save**. History counts actual listening after half a song or 30 seconds, whichever comes first; a seek does not count as listening time. Use **Clear listening history** in Overview to erase listening events. **Delete memory** also clears the saved queue and position. Playlists and favorites survive both actions. [Privacy and retention](../privacy.md)

## Reconnect and resume

If the SSD disconnects, reconnect the same SSD and relaunch the local service through its usual launcher. Open Music, scan if the files moved, and explicitly select **Play** or resume from the saved position. With Auto-save enabled, a fresh app session can restore the last saved queue and position paused. A sudden disconnect can leave the latest checkpoint behind the playhead. When two tabs change the same playlist or saved player state, refresh the stale view before applying further edits.
