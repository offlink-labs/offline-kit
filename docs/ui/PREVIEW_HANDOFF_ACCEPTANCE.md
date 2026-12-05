# Bounded preview and named app handoff slice

This M6 slice extends the local catalog browser with text previews and two
named Mac app handoffs. The browser sends only a numeric catalog item ID and an
app key; it never sends a filesystem path or command. FastAPI resolves the
indexed item and accepts only files under an approved SSD content directory.
The compiled UI renders preview text as escaped text, not active HTML.

## Behavior

- `GET /api/items/{id}/preview` supports indexed text/code files with known
  extensions. It reads at most 64,001 bytes from a regular file no larger than
  512,000 bytes and returns at most 64,000 decoded bytes plus a truncation flag.
  PDF, ZIP, ZIM, media, binary, and unsupported files are not previewed.
- `GET /api/items/{id}` reports `preview_available` and the named handoffs.
  A Kiwix handoff applies to cataloged `.zim` files under `knowledge/`; a VS Code handoff
  applies to text/code files under `projects/` and `repositories/`. The UI shows
  whether the configured application bundle exists.
- `POST /api/items/{id}/open` takes only `{"app":"kiwix"}` or
  `{"app":"vscode"}` when that app is allowed for the item. It requires a
  matching same-origin `Origin`, a per-process CSRF token from `/api/session`,
  and same-origin fetch metadata when present. The backend uses `/usr/bin/open`
  with a fixed app bundle path and argument list; it never invokes a shell.
- Every catalog file is opened through nofollow directory descriptors. A
  traversal path, symlinked file or intermediate directory, changed SSD root,
  symlinked catalog, missing file, or unsupported format fails closed. Responses
  are `no-store`; the UI cannot be framed by another site.

The default app bundles are `/Applications/Kiwix.app` and
`/Applications/Visual Studio Code.app`. No application installation or external
download occurs in this slice. A Mac with another install path needs a reviewed
configuration change. Launching an app may modify that app's own recent-file
state; it does not write or delete the source file through this API.

## Local fixture evidence

`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_web -q` passed 11
temporary-root tests, including preview size limits, traversal, symlinked
catalog paths, changed mount identity, origin/CSRF rejection, and fake app
launches. `cd frontend && npm run build` passed TypeScript and Vite compilation
from locally installed dependencies. Tests inject fake app bundles and a fake
launcher; they never start a real application or alter user files.

## Remaining acceptance

### VLC real playback (pending)

On 2026-11-15, VideoLAN's detached signature for the staged VLC 3.0.24 Apple
Silicon DMG was independently verified against the published VideoLAN key.
The standard app-bundle copy completed to `/Applications/VLC.app`. Launch
Services could not resolve `org.videolan.vlc` (`open -b` failed), and
`lsregister -f` returned `-10822 from spotlight`. No visible VLC window or
playback was observed. This is installation/provenance evidence only; it does
not pass real media handoff or offline playback acceptance. Retry acceptance
after normal macOS Launch Services registration works, with Wi-Fi disabled;
record the exact SSD audio and video files opened and restore Wi-Fi afterward.
The Mac was restarted and the standard registration/launch commands were
retried on 2026-11-15; registration still returned `-10822 from spotlight`,
and launch still returned `kLSNoExecutableErr`. The installed bundle metadata
names `VLC` as the executable, and the arm64 executable is present. No playback
acceptance has passed.

Follow-up diagnostics found `mdutil` reports “Spotlight server is disabled”
for both `/` and `/Volumes/OFFLINE-KIT`. A targeted metadata import of the VLC
bundle did not fix user-context registration or launch. After `/Applications`
was removed from Search Privacy, `mdutil -i on /` reported that it must be run
as root. The user reported completing that command, but this execution context
still reports Spotlight disabled and normal Launch Services registration
fails. The host UI path is needed to continue.

The user reported VLC open on 2026-11-15, and the Library identifies the
configured `/Applications/VLC.app`. A prior attempt with temporary synthetic
samples timed out before playback could be observed. In the current check, four
second WAV and MP4 samples were created, indexed as Ready offline, and sent
through the same CSRF-protected `/api/items/{id}/open` handoff used by the UI.
Both requests returned HTTP 200 with `status: opened`; macOS `lsappinfo`
identified the running foreground process as VLC 3.0.24. Direct `open -a`
requests for both files also returned successfully. The samples were removed
and a catalog refresh deleted both stale entries with no indexing errors.
This confirms that macOS accepted both file handoffs while VLC was running. In
a follow-up browser session, a temporary 5-second 440 Hz WAV tone was indexed
and opened through the Library's **Open in VLC** action. The UI showed “Sent to
the installed local app,” and the user confirmed hearing the tone. The temporary
file was removed and the catalog refreshed (one stale entry deleted). This
confirms actual audio playback with Wi-Fi on. The user also confirmed visible
VLC playback of the synthetic MP4 during this check. Real audio and video
handoff/playback acceptance is complete with Wi-Fi on. Disconnected playback
acceptance was not run.

## Real target-Mac handoff check

On 2026-11-14, with Wi-Fi disabled in System Settings, the production local
browser UI opened `knowledge/kiwix/wiktionary_en-simple_all_nopic_2026-10.zim`
in the installed Kiwix app. Kiwix displayed the “Wiktionary in Simple English”
archive and its Main Page. In the same disconnected session, the UI opened
`projects/offline-lab/main.py` in Visual Studio Code; the Code window title and
file URL identified that exact SSD file. Wi-Fi was restored afterward and
reconnected to its prior network. This confirms both actual app handoffs while
offline on the connected target Mac; it does not establish coverage across
other macOS releases or Mac hardware.

The path passed to macOS Launch Services is
validated immediately before the handoff, but a separate local process with
write access to the SSD could race that path between validation and the app's
open. This slice assumes the encrypted SSD and local user account are trusted;
it does not defend against a malicious local process with write access.
Download, indexing, chat, retention, installer detection beyond the two fixed
bundle paths, and other format previews remain separate M6 work.
