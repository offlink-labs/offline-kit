# Phone maps evaluation build

This standalone static app under `apps/pwa/` uses MapLibre, PMTiles and the
Protomaps style from the desktop lockfile. It needs a secure browser context
with OPFS writable files, Web Locks, service workers, IndexedDB and WebCrypto.

## Prepare a private build

From the repository root, with the locked desktop frontend dependencies already
staged, run the following against the existing MAP-01 overview directory. The
output directory must be new.

```sh
python3 apps/pwa/maps/build.py "$OVERVIEW_DIR" "$BUILD_DIR" --evaluation-regions
```

The private rehearsal on this SSD is staged in `apps/pwa/dist/`. The matching world and Atlanta PMTiles files are in its sibling `apps/pwa/device-inputs/`. Both directories are ignored by Git. Serve only the build directory.

The builder checks the byte count and SHA-256 of every declared viewer dependency.
It includes the local scripts, stylesheet, worker, glyphs and sprites in a
versioned cache inventory. The world and regional PMTiles files stay separate.
The optional evaluation flag adds the three MAP-02 candidate fingerprints
for private trials. The default includes only the pinned overview fingerprint.

Serve the output as static files on the same private HTTPS origin and path for
the whole trial. Serve JavaScript modules with a JavaScript MIME type. Localhost
is a secure context for development. Record the SHA-256 of `worker.js` and the
candidate archive. Moving to a different origin uses different browser storage. The viewer verifies each asset before committing it to IndexedDB.

1. Open `index.html` and choose **Prepare offline viewer** while connected.
2. Select the map edition and its original PMTiles file in Files. Choose **Save
   selected map**, then **Open saved map**. A mismatched input fails verification.
3. Reopen the same URL with the host disconnected. Select the edition and open
   its saved copy. Repeat in each supported browser and Home Screen context.
4. **Remove saved copy** removes that archive from this origin's private map
   directory. Keep the original available for recovery after browser eviction.

The adapter verifies the immutable input, writes in 1 MiB chunks, closes the
atomic OPFS writer, and verifies the saved contents. Each open verifies a fresh
snapshot before the PMTiles reader seeks into that file. Cancellation retries
from the original file. A terminated write can leave an empty entry, which
fails verification and can be replaced or removed. Content digests identify
editions. A Web Lock serializes writes and removals across tabs. Archives
are limited to 100 MB because WebCrypto hashes a whole archive at once.
Phone storage, memory and battery limits still require device measurements.

## Rehearse before physical testing

`check.mjs` starts a loopback server on a disposable port and uses a temporary
browser profile. Supply an installed Playwright module, a private evaluation
build, and the two original archives. The test modifies only disposable copies.
For an HTTPS rehearsal set `MAP04_LOCAL_CERT` and `MAP04_LOCAL_KEY` to a
disposable server certificate and key. Chromium trusts that certificate's public
key for the test process. Keep the key outside the served directory.

```sh
PLAYWRIGHT_MODULE="$PLAYWRIGHT_PATH" node apps/pwa/maps/check.mjs chromium \
  "$BUILD_DIR" "$OVERVIEW_DIR/world.pmtiles" "$ATLANTA_CANDIDATE"
```

For simulator Safari, start the iOS simulator and a local Safari WebDriver
session. `check_simulator.py BUILD_DIR ATLANTA_CANDIDATE SESSION_ID` uses
that session on loopback port 4727. It supplies a disposable File selection,
exercises the same save/open controls, stops the origin and reloads the viewer.
Use the [MAP-04 device matrix](../../../docs/evidence/maps/map04/README.md)
for physical trials, proposed performance budgets and required evidence.

## Deployment boundary

This is an experimental evaluation app, not an accepted phone release. No server,
certificate, account, private trial directory or map archive is included in the
clean source tree. Provision a new private HTTPS trial separately before physical
device testing; do not reuse historical host addresses or expired certificates.
The desktop application does not load or enable this prototype.
