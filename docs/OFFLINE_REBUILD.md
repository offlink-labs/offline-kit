# Offline Mac rebuild inventory

The read-only inventory checks staged bytes and recorded provenance. It does
not install tools, build dependencies or prove recovery on an empty Mac.
The M7 step-1 plan and assessment evidence are in [M7_PROVISIONING.md](M7_PROVISIONING.md).

## Before Git or Make on a new Mac

Run `bash /Volumes/OFFLINE-KIT/offline-kit/bootstrap.sh developer-tools` first.
It works without Make and checks the selected installation instead of trusting
Apple's launcher files. If tools are missing, it gives verified staged-installer
instructions where available and the explicit online alternative
`xcode-select --install`. Follow [Git and Make setup](COMMAND_LINE_TOOLS.md),
then rerun the check. Normal prebuilt UI startup and Bash ejection do not need CLT.

## Choose the target profile

- `config/provisioning-m1.json`: the confirmed MacBook Air (2020), Apple M1,
  8 GB, macOS Golden Gate 27.2. Uses the existing SSD Python 3.12.16 runtime
  and a separately reviewed compatible Apple Command Line Tools installer.
- `config/provisioning.json`: the original macOS 14+ baseline. Python 3.12.10
  package assessment is now accepted; Git remains unstaged for that broad OS
  range. This is not the M1's current profile.
- `config/provisioning-m5-runtime.json`: the historical five-artifact custom
  runtime subset, restricted to macOS 26.2–26.x by CLT 26.6. It does not include
  the full application/frontend/model inventory and rejects macOS 27.2.

From the checkout on a provisioned SSD, inventory the reported M1 target with:

```sh
projects/offline-lab/.venv/bin/python scripts/provision.py plan --root . --manifest config/provisioning-m1.json --macos-version 27.2
projects/offline-lab/.venv/bin/python scripts/provision.py verify --root . --manifest config/provisioning-m1.json --macos-version 27.2
```

On the actual target, supply `--macos-version "$(sw_vers -productVersion)"` to
check its current OS. Passing an explicit version on the development Mac checks
that declared target, not the development host. Existing `make provision-plan`
and `make provision-verify` retain the original baseline default. These Python
commands avoid Apple's `make`/developer-tools prompt on an unprovisioned host;
they still require a working interpreter, so they are not the first bootstrap
step on an empty machine.

`plan` returns zero for a valid inventory even when artifacts are blocked.
`verify` returns one for blocked artifacts. Invalid metadata or an actual OS
outside the profile returns two, before hashing. No network access is performed.

## Compatibility and provenance contract

Schema 1 gains optional `target.maximum_version_exclusive` and per-artifact
`maximum_macos_exclusive`. Minimums are inclusive; maximums are exclusive.
A bounded artifact must support the entire bounded profile. An omitted bound
retains legacy behavior; it is not evidence of testing on every future OS.
The optional `--macos-version` checks the requested OS against that interval.

Each artifact records its pinned version, architecture, relative path and local
SHA-256. Publisher evidence may be a published SHA-256, canonical SHA-512
`publisher_integrity`, or reviewed Apple package signature. The verifier checks
file digests and required metadata; it does not repeat live signature assessment
or authenticate a source URL simply because `publisher_reviewed` is true.
Derived caches/bundles require local hashes and build provenance. Symlinked,
nonregular or escaping artifact paths are rejected. Project-definition files
are hashed as components alongside their lockfiles.

## Runtime and dependency inventory

| Role | Staged artifact / contract |
| --- | --- |
| Git and Make | Full standalone Apple Command Line Tools DMG matched to target OS; not the Software Update cache or a copied `/usr/bin/git` |
| Python | Existing native arm64 CPython 3.12.16 archive with bundled OpenSSL/gettext and notices; minimum macOS 26.0 because of bundled libraries |
| Python fallback | Official PSF universal2 3.12.10 package in the broad baseline; Apple signature/notarization checks now pass outside the restricted sandbox |
| Python project | Ignored `projects/offline-lab/uv.lock` and matching `pyproject.toml`, plus tracked template; 15 wheels match the lock hashes |
| uv | Pinned 0.13.7 arm64 archive, published digest and staged GitHub attestation |
| Ollama | Pinned 0.40.16 archive, published release digest; M6 automatic install already passed on M1 |
| Frontend tools | Node 22.23.5 arm64 plus separately staged npm 11.21.2 CLI; do not use Node's bundled older npm for this release |
| Frontend inputs | `package.json`, `package-lock.json`, original staged npm cache, revalidated with the updated Node/npm toolchain |
| Static UI | M6 six-tab archive SHA-256 `948f08413e27de5138c1709449a85ba9d3c9b3652a46a6b3f91d5b888bbe5916`, including local fonts/OFL and runtime notices |
| Chat model | Gemma 3 1B weights, config, template, parameters, license, manifest and terms notice; each component hash is checked |

Exact artifact hashes, URLs, licenses and evidence are recorded in the manifests.
Downloaded artifacts and personal project files remain ignored by Git.
The current SSD Python store includes the working arm64 3.12.16 runtime; the
old statement that only an x86_64 interpreter was present is superseded.

The operational rebuild source is `projects/offline-lab/uv.lock`. Its staged
FastAPI 0.162.4 and Uvicorn 0.54.0 cover the baseline six-tab app. The separate
`requirements-web.txt` CI/test environment uses different pins and HTTPX;
that test environment is not covered by this wheelhouse. The optional pypdf 7.1.0 wheel is now separately staged and SHA-256 checked; see
[M7 release hardening](M7_RELEASE_HARDENING.md). Argos/translation, embedding packages/models, Kiwix and other external readers
need separate inventories before a full-feature replacement-machine claim.
Without pypdf, PDF entries fall back to metadata rather than extracted text.

## Next acceptance gate

After the target inventory passes, rehearse from disposable empty directories:
restore the reviewed runtime, export hash-pinned requirements from the frozen
lock, install the staged wheels with `uv pip sync --offline --no-index
--require-hashes`, then confirm with `uv sync --offline --frozen`. Frozen sync
alone does not populate an empty cache from the staged wheelhouse. Use the
staged Node with the pinned npm CLI for `npm ci --offline` and the frontend
build. The [tested command sequence and successful rehearsal](M7_OFFLINE_REHEARSAL.md)
record this correction. Start loopback-only services and
verify local search, model inference and the UI while disconnected. Host-tool
installation, license acceptance and clean-M1 execution remain explicit steps.

Do not overwrite the working environment for this rehearsal. A passing artifact
inventory or fake-SSD test is not clean-Mac acceptance. Final target performance,
backup/restore and physical-remount checks remain in [TARGET_M1_ACCEPTANCE.md](TARGET_M1_ACCEPTANCE.md).


## Alternate paths and accounts

See [M7 portability/recovery](M7_PORTABILITY_RECOVERY.md) for the tested alternate
mount/user-home behavior and the destination-account checklist. Paths with spaces
must be quoted. After a mount name change, run `bash scripts/serve_ui_offline.sh`
before using the environment directly. The launcher checks storage, then repairs
the interpreter link and Python home for a moved kit with its matching staged
CPython 3.12 runtime. It does not download dependencies or rewrite installed
console scripts. For a missing runtime, incompatible Mac, or other environment
layout, recreate the environment from the staged locked artifacts. Default app
discovery checks the current user's Applications folder and then system apps;
explicit Settings overrides may need reselection. Actual account permissions
and target-M1 provisioning remain separate from the development fixtures.


## Release-hardening tool update

The M7 release candidate supersedes the earlier Node 22.12.0/npm 11.6.2 tool
selection with Node 22.23.5/npm 11.21.2. Updated provisioning manifests verify
the new archives and frontend inputs; the unchanged package cache and static
UI bundle passed a new offline rebuild. Previous archives remain for diagnosis,
not automatic fallback. Use the explicitly staged npm CLI with the staged Node,
not the older npm bundled inside Node. The scoped npm advisory review is dated
and expires; check [release-hardening evidence](M7_RELEASE_HARDENING.md) before a
new build. CI obtains that exact CLI through `scripts/prepare_npm_ci.py`, verifies
its digest, and never runs the bundled npm installer.

The optional SSD PDF adapter was updated from pypdf 5.9.0 to 7.1.0 after isolated
PDF/index tests. Its wheel is `installers/staged/pypdf-7.1.0-py3-none-any.whl`,
SHA-256 `47cca6b24bdcf4c4d65b5f7b8b972535c61710a061261e737688777cfd9a7bfb`.
For reconstruction, install this verified wheel into a new temporary target
using a compatible Python and offline/no-dependency installation, test it, then
retain the old `python/index-tools` directory before activating the new target.
Do not overlay different package versions in one target. No host Python package
was changed; the previous SSD adapter is retained at
`python/index-tools-before-7.1.0-20261113`. It is excluded from the active import
path. Running processes need a normal restart to load updated modules.


`make ui-build` requires the reviewed Node/npm versions before it installs
anything. On macOS arm64, the Make target prepends the tracked wrappers in
`scripts/ui-build-tools/` itself, so the caller's interactive PATH does not
need setup. The wrappers read the frontend pins, match them to
publisher-reviewed provisioning records, verify both staged archive hashes,
and extract into an ignored, version-specific `.build-tools/ui-build/` cache.
They record and recheck tree hashes for extracted files, modes and links on
reuse. They never download or replace host tools. A pin or reviewed manifest
update selects a new cache directory; missing or mismatched staged artifacts
fail closed.

To put the wrappers first for direct Node/npm commands in a shell, configure
zsh with `python3 scripts/configure_ui_build_path.py`. For manual rebuild
reproduction, use the documented direct `node <npm-package>/bin/npm-cli.js`
commands in the rehearsal.


## Temporary Picomatch build restriction

`make ui-build` now delegates to `scripts/build_ui.py` after the existing toolchain
check. It verifies and extracts the pinned npm archive, applies the reviewed
parenthesis restriction before npm executes, and verifies the frontend copy
before Vite executes. Direct npm build commands do not provide this enforcement.
The release toolchain combines the official npm 11.21.2 archive with five
hash-pinned registry artifacts listed in `config/npm-toolchain-components.json`.
The replacements provide tar 8, glob 15 and minimatch 11. The kit adapts
pacote's extraction call to the tar 8 streaming interface. Qualification covers
the locked UI install and build commands on Node 22.23.5.

While connected, prepare an empty cache and a reusable toolchain archive:

```sh
python3 scripts/build_ui.py --online --work-dir /tmp/kit-online --cache /tmp/kit-cache --review-mode review --review-mode screen-review
```

Retain `npm-qualified.tar` from that directory alongside the populated cache.
With the staged Node on PATH, rebuild offline in a fresh work directory:

```sh
python3 scripts/build_ui.py --work-dir /tmp/kit-offline --cache /tmp/kit-cache --npm-archive /tmp/kit-online/npm-qualified.tar
```

For a provisioned SSD, stage the five original registry tarballs beside
`installers/staged/npm-11.21.2.tgz` using their registry filenames. Both Mac
profiles record the component hashes. The wrapper and build driver derive
the same qualified toolchain and check its complete archive digest before use.
The existing npm package cache remains compatible with the unchanged frontend lockfile.

The mitigation review expires 2026-12-13; expired or changed reviewed inputs
block builds until revalidated. It rejects all parenthesized glob patterns,
including escaped literals. See [enforcement evidence](product/evidence/br02/picomatch-mitigation/README.md).
