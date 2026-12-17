# Third-party notices and license inventory

Original OFFLINE-KIT code is AGPL-3.0-only under [LICENSE](LICENSE).
Third-party materials retain their own licenses. Preserve their notices and terms.

## Static UI and fonts

The bundled React, React DOM and scheduler runtime code is MIT-licensed. The UI
packager includes their full installed license texts in `THIRD_PARTY_NOTICES.txt`
and includes all three font notices in the static assets. Poppins, Lexend and
JetBrains Mono use OFL-1.1; their license texts are in
[`frontend/public/assets/licenses`](frontend/public/assets/licenses).

The interface also bundles MapLibre, PMTiles, Protomaps styling and their runtime
dependencies. Preserve [map runtime notices](frontend/public/assets/licenses/Map-runtime-NOTICES.txt),
[PMTiles](frontend/public/assets/licenses/PMTiles-LICENSE.txt),
[Protomaps styling](frontend/public/assets/licenses/Protomaps-basemaps-LICENSE.txt),
[murmurhash](frontend/public/assets/licenses/murmurhash-js-LICENSE.txt), and
[sprite notices](frontend/public/assets/licenses/Map-sprites-LICENSE.txt).
The packager copies these files into `frontend/dist/assets/licenses/`.

The ebook reader includes vendored Foliate, fflate and zip.js. Their source,
revision, local changes and license texts are in
[frontend/vendor/foliate-js](frontend/vendor/foliate-js/PROVENANCE.json).
Generated `frontend/dist/reader-notices.txt` retains those MIT and BSD notices.
The handbook carries [Astro/Starlight notices](docs/site/public/THIRD-PARTY-NOTICES.txt)
as `manual/THIRD-PARTY-NOTICES.txt`; its build source is under `docs/site/`.
Map glyph and database terms are separate from the software licenses; see
[map data notices](resources/maps/DATA_NOTICE.md).

Development dependencies are build inputs, not part of the static runtime
archive by default. Preserve their notices when distributing tool caches or
source packages. MPL-2.0 components (including build-tool binaries/certifi) and
other dependencies remain under their own terms; this inventory is not a grant
to relicense those components as AGPL.

## Python and frontend inventory

The optional Beta updater uses the hash-locked packages in
[`requirements-updater.txt`](requirements-updater.txt). Exact inspected wheel hashes
and embedded license texts are retained in the [wheel review](docs/third-party/updater-wheel-review.json)
and [updater notices](docs/third-party/updater-NOTICES.txt). These dependencies are
CI/test inputs and an explicit updater prerequisite; normal setup and startup do
not install them. Preserve the applicable publisher notices when distributing
wheels or a runtime containing these packages.

The shared product contract includes Unicode 13 assignment and case-folding data
in [schemas/product/unicode-13.json](schemas/product/unicode-13.json), generated
from CPython's local Unicode 13 database. Its generated TypeScript bundle retains
the same data. See the [data provenance](schemas/product/README.md) and bundled
[Unicode notice](schemas/product/UNICODE-LICENSE.txt). No runtime download occurs.

Exact public package versions, scopes and license provenance are recorded in
[`config/release-dependencies.json`](config/release-dependencies.json).
Frontend declarations come from the committed package lock. The table below is
a historical toolchain summary, not the complete current runtime inventory;
use the versioned JSON inventory and bundled component notices above for the
current distribution. Python declarations
were checked against each exact PyPI version's metadata on 2026-11-13. The
operational-runtime list describes the staged runtime snapshot, separate from
the fully pinned CI environment. CI checks reject drift in frontend/CI entries.

| Ecosystem | Package | Version | License | Scope |
| --- | --- | --- | --- | --- |
| PyPI | annotated-doc | 0.0.6 | MIT | ci, operational-runtime |
| PyPI | annotated-types | 0.8.0 | MIT | ci, operational-runtime |
| PyPI | anyio | 4.16.0 | MIT | ci, operational-runtime |
| PyPI | certifi | 2026.10.23 | MPL-2.0 | ci |
| PyPI | click | 8.5.1 | BSD-3-Clause | ci, operational-runtime |
| PyPI | duckdb | 1.5.6 | MIT | operational-runtime |
| PyPI | fastapi | 0.136.3 | MIT | ci |
| PyPI | fastapi | 0.162.4 | MIT | operational-runtime |
| PyPI | h11 | 0.16.0 | MIT | ci, operational-runtime |
| PyPI | httpcore | 1.0.9 | BSD-3-Clause | ci |
| PyPI | httpx | 0.28.1 | BSD-3-Clause | ci |
| PyPI | idna | 3.20 | BSD-3-Clause | ci, operational-runtime |
| PyPI | opentelemetry-api | 1.45.2 | Apache-2.0 | operational-runtime |
| PyPI | pydantic | 2.14.3 | MIT | ci, operational-runtime |
| PyPI | pydantic-core | 2.50.4 | MIT | ci, operational-runtime |
| PyPI | pypdf | 7.1.0 | BSD-3-Clause | ci |
| PyPI | starlette | 1.10.0 | BSD-3-Clause | ci, operational-runtime |
| PyPI | typing-extensions | 4.16.0 | PSF-2.0 | ci, operational-runtime |
| PyPI | typing-inspection | 0.4.5 | MIT | ci, operational-runtime |
| PyPI | uvicorn | 0.48.0 | BSD-3-Clause | ci |
| PyPI | uvicorn | 0.54.0 | BSD-3-Clause | operational-runtime |
| npm | @emnapi/core | 2.0.0-beta.2 | MIT | frontend-build |
| npm | @emnapi/runtime | 2.0.0-beta.2 | MIT | frontend-build |
| npm | @emnapi/wasi-threads | 2.2.0 | MIT | frontend-build |
| npm | @napi-rs/wasm-runtime | 1.2.6 | MIT | frontend-build |
| npm | @oxc-project/types | 0.156.0 | MIT | frontend-build |
| npm | @rolldown/binding-android-arm-eabi | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-android-arm64 | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-darwin-arm64 | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-darwin-x64 | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-freebsd-x64 | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-linux-arm-gnueabihf | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-linux-arm64-gnu | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-linux-arm64-musl | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-linux-ppc64-gnu | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-linux-s390x-gnu | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-linux-x64-gnu | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-linux-x64-musl | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-openharmony-arm64 | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-wasm32-wasi | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-win32-arm64-msvc | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/binding-win32-x64-msvc | 1.2.19 | MIT | frontend-build |
| npm | @rolldown/pluginutils | 1.1.0 | MIT | frontend-build |
| npm | @tybys/wasm-util | 0.10.4 | MIT | frontend-build |
| npm | @types/react | 19.3.0 | MIT | frontend-build |
| npm | @types/react-dom | 19.3.0 | MIT | frontend-build |
| npm | csstype | 3.2.3 | MIT | frontend-build |
| npm | detect-libc | 2.1.2 | Apache-2.0 | frontend-build |
| npm | fdir | 6.5.0 | MIT | frontend-build |
| npm | fsevents | 2.3.3 | MIT | frontend-build |
| npm | lightningcss | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-android-arm64 | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-darwin-arm64 | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-darwin-x64 | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-freebsd-x64 | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-linux-arm-gnueabihf | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-linux-arm64-gnu | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-linux-arm64-musl | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-linux-x64-gnu | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-linux-x64-musl | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-win32-arm64-msvc | 1.33.0 | MPL-2.0 | frontend-build |
| npm | lightningcss-win32-x64-msvc | 1.33.0 | MPL-2.0 | frontend-build |
| npm | nanoid | 3.3.20 | MIT | frontend-build |
| npm | picocolors | 1.1.1 | ISC | frontend-build |
| npm | picomatch | 4.0.7 | MIT | frontend-build |
| npm | postcss | 8.5.32 | MIT | frontend-build |
| npm | react | 19.3.1 | MIT | frontend-runtime |
| npm | react-dom | 19.3.1 | MIT | frontend-runtime |
| npm | rolldown | 1.2.19 | MIT | frontend-build |
| npm | scheduler | 0.28.0 | MIT | frontend-runtime |
| npm | source-map-js | 1.2.2 | BSD-3-Clause | frontend-build |
| npm | tinyglobby | 0.2.17 | MIT | frontend-build |
| npm | tslib | 2.9.1 | 0BSD | frontend-build |
| npm | typescript | 6.0.3 | Apache-2.0 | frontend-build |
| npm | vite | 8.3.7 | MIT | frontend-build |

## npm build-tool bundle

The selected npm 11.21.2 publisher archive contains 144 unique package/version
records. Their metadata and scope are also in `config/release-dependencies.json`;
they are separate from the frontend runtime table above. Declared licenses
include Artistic-2.0, MIT, ISC, Apache-2.0, BSD-2-Clause, BSD-3-Clause,
BlueOak-1.0.0, CC-BY-3.0 and CC0-1.0. The legacy `Apache 2.0` declaration for
qrcode-terminal is normalized to SPDX `Apache-2.0` in the inventory.
Retain the unmodified publisher archive and its bundled license/notices when
transferring this build tool. Node's bundled older npm is not the selected CLI.

## Host tools, model and library content

Host installers and cached tool archives remain separate from a toolkit source
release. Their versions, publisher evidence, source URLs and terms are recorded
in `config/provisioning*.json` and the release-hardening evidence. Keep the
vendor license/notice files inside those archives. Apple installers carry Apple
terms; Python, uv, Node/npm and Ollama have their own notices. Installing a staged
artifact does not grant permission to redistribute every artifact publicly.

Gemma model weights retain the Gemma terms and bundled license/notice components.
Downloaded library items retain their recorded licenses and provenance in
`config/library-packs.json`; the source release excludes downloaded content,
models, installers, project files and private UI state, except for the explicitly
bundled map overview, glyphs, sprites and Natural Earth gazetteer described below.
Source metadata alone is
not an independent license grant or a blanket redistribution clearance.

## Translation evaluation artifacts

The proposed Bergamot translation engine is `@browsermt/bergamot-translator`
0.4.9 (MPL-2.0), evaluated from the pinned artifact recorded in
`docs/M5_TRANSLATION_ASSET_MANIFEST.md`. The selected Mozilla Translations
`en-es` and `es-en` model files are also MPL-2.0; Mozilla states this in its
README and confirmed it for released weights in issue #1434, resolved by merged
PR #1454. See the [notice review](https://github.com/offlink-labs/offline-kit/blob/7390882ace115a69999abc3f4993776312b54c06/docs/evidence/translation/M5_TRANSLATION_NOTICE_REVIEW.md).
The local npm package copy does not contain a standalone MPL license file.
Before any distribution, include the official MPL-2.0 text, preserve upstream
notices and attribution, and provide a reasonable way to obtain corresponding
source for covered executable components.

The staged Argos en-es package is only for local evaluation. An Argos maintainer
has stated `.argosmodel` binaries use MIT/CC0, but the exact archive has no
license field/file and package-wide training-data and embedded-component
questions remain unresolved. Do not redistribute this staged archive. No
translation model binaries are included in the source tree.

## Rechecking

Run `python3 scripts/check_release.py` for current-tree credential/path and
license-metadata checks. Add `--installed-frontend` after a locked npm install to
check runtime license texts. `scripts/audit_dependencies.py --online` is a
separate, explicit network advisory lookup; it sends public package coordinates
only. A passing metadata check is not a comprehensive legal review.

## Worldwide map preview

The kit archive includes `maps/packages/global-overview/world.pmtiles`, a
Protomaps OpenStreetMap-derived worldwide overview. It is distributed map data,
not only a reference to a future download. Preserve the adjacent `NOTICE.md`
and [tracked map data notice](resources/maps/DATA_NOTICE.md), which identify
OpenStreetMap attribution, the [ODbL 1.0 license](https://opendatacommons.org/licenses/odbl/1-0/), source snapshot and extraction
recipe. Preserve `fonts/OFL.txt` for the bundled Noto glyphs and the sprite notice.

The worldwide overview includes landcover from Daylight Map Distribution.

© ESA WorldCover project 2020 / Contains modified Copernicus Sentinel data (2020) processed by ESA WorldCover consortium.

See the [WorldCover 2020 v100 source](https://doi.org/10.5281/zenodo.5571936),
[CC BY 4.0 license](https://creativecommons.org/licenses/by/4.0/) and
[processing details](resources/maps/DATA_NOTICE.md#worldwide-landcover).

The packaged city and country index is derived from [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) public-domain populated places and country data. The builder checks both inputs against the hashes in config/map-gazetteer.json. The build reads `resources/maps/places.sqlite.gz` from the source tree and verifies the decompressed data. The release archive contains `maps/packages/gazetteer/natural-earth-5.1.2-5.1.1/places.sqlite`.

Custom downloads use the [Protomaps basemap](https://docs.protomaps.com/basemaps/downloads), including © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL 1.0 and Natural Earth. Each area is assembled on the user's device. Preserve visible attribution when sharing map images. Review applicable database obligations before redistributing archives.
