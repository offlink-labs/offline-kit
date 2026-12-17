# Check and rebuild the local runtime

If your drive is already set up, try [opening Offline Kit](../GETTING_STARTED.md#5-open-the-app) first. The built interface and the Bash eject script work without Git or Make. A rebuild needs a compatible Mac, the staged runtime and the matching dependencies. A source checkout alone won’t provide them.

## Before Git or Make on a new Mac

In Terminal, open the folder containing `bootstrap.sh`. Check Apple Command Line Tools without invoking Make.

```sh
bash bootstrap.sh developer-tools
```

**READY** means Git and Make both work. The check makes no changes. Apple’s launcher files can exist even when the tools are missing. If the check fails, choose one of the following paths and repeat the check.

### Install offline from the drive

If the drive’s Python verifier works and finds a compatible installer, it checks the staged image against the recorded hash and signature information. Use only the folder and filename it prints.

1. In Finder, press **Command-Shift-G**, paste the folder and open the named disk image.
2. Find **Command Line Tools.pkg**. In Terminal, type `pkgutil --check-signature` followed by a space. Drag the package into Terminal and press Return. Stop unless the result confirms **signed Apple Software**.
3. Open the package and follow Apple’s prompts. Keep the Mac disconnected for an offline test. If verification or compatibility fails, stop. Never choose an image by filename alone.
4. Rerun the check. For a test record, capture `xcode-select -p`, `pkgutil --pkg-info=com.apple.pkg.CLTools_Executables`, `git --version` and `make --version`.

### Install while online

If the verifier or a compatible package is missing, connect to the internet and run `xcode-select --install`. Accept Apple’s prompts and wait for installation to finish. If the dialog offers no package, see [Apple’s installation guide](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools) and [developer downloads](https://developer.apple.com/download/all/?q=Command%20Line%20Tools).

### Select an existing installation

If the standalone installation is complete but inactive, an administrator can run `sudo xcode-select --switch /Library/Developer/CommandLineTools`. For full Xcode, use **Xcode → Settings → Locations**. See [Apple’s selection guidance](https://developer.apple.com/documentation/xcode/configuring-command-line-tools-settings). Recheck after a macOS update.

## Alternate paths and accounts

Unlock the original drive and open the kit folder at its current path. Quote paths containing spaces. Check that the new account can read your files and write to the runtime directories. Private backups may need an authorized ownership transfer. Keep their permissions private.

On builds with relocation support, run the launcher before invoking the virtual environment directly.

```sh
bash scripts/serve_ui_offline.sh
```

After checking storage, the launcher can repair the interpreter link and Python home for a moved environment with its matching staged CPython 3.12 runtime. It leaves installed console scripts unchanged. If the interpreter is missing, the layout differs or the Mac is incompatible, stop and verify the inventory below. Older builds may require a rebuild after a move.

Reselect any saved application paths in Settings. If you use the home Makefile shortcut, check its `FILE=` override. Restart services, then repeat the [offline exercise](../GETTING_STARTED.md#7-try-it-without-internet). The [portability record](M7_PORTABILITY_RECOVERY.md) describes the earlier test conditions.

## Start Ollama

Search and Library can work while Chat is unavailable. Chat needs Ollama on the Mac and a model on the drive.

If the launcher offers a staged installation, answer `y` only if you want Ollama in your home Applications folder. This requires a working kit Python environment. The helper verifies the registered ZIP, app identity, signature and macOS assessment before installation. It preserves existing apps and downloads no models. Leave macOS security checks enabled.

To check the staged installer without installing it, run the following check.

```sh
projects/offline-lab/.venv/bin/python scripts/install_ollama_offline.py --verify-only
```

If you declined earlier or Chat stopped, run `bash bootstrap.sh start` in another Terminal window in the kit folder. Choose **Refresh local status** in Settings or Chat if available. Check `logs/ollama.log` locally if startup fails. The kit uses `127.0.0.1:11435`. It leaves an existing service on 11434 alone.

With networking disconnected, open a known passage and compare a Chat answer with its citation. Ask an unrelated question and check that Chat supplies no invented citation. [Stop and eject](../GETTING_STARTED.md#safe-shutdown-and-removal), reconnect and confirm that the model starts again without another installation. If shutdown times out, wait and retry. Keep private prompts and paths out of test records.

## Choose the target profile

For a rebuild, check the profile against the Mac and the staged files. The profiles describe particular inventories.

| Profile in config/ | Scope |
| --- | --- |
| provisioning.json | Original macOS 14+ baseline. Check for missing host tools separately. |
| provisioning-m1.json | M1 with 8 GB on macOS 27.2, CPython 3.12.16 and a matching Command Line Tools image. |
| provisioning-m5-runtime.json | Historical runtime subset for macOS 26.2 through 26.x. It excludes the full app and models. |

## Compatibility and provenance contract

The minimum OS version is inclusive and the upper bound is exclusive. A missing upper bound gives no assurance about future macOS versions. Verification checks local hashes, paths and recorded publisher evidence. Check Apple’s live package signature separately before installation.

## Runtime and dependency inventory

For the M1 profile on the target Mac, run these local checks from a provisioned kit with a working interpreter. Change the manifest for another target.

```sh
PY=projects/offline-lab/.venv/bin/python
PROFILE=config/provisioning-m1.json
"$PY" scripts/provision.py plan --root . --manifest "$PROFILE" --macos-version "$(sw_vers -productVersion)"
"$PY" scripts/provision.py verify --root . --manifest "$PROFILE" --macos-version "$(sw_vers -productVersion)"
```

A valid plan can list blocked items. Verification returns 1 for blocked items and 2 for invalid metadata or an incompatible target. Resolve every blocker before rebuilding. On a Mac without a working verifier, use a verified compatible environment to check the files first.

Check the Python runtime, uv, project definition, frozen lock and wheel hashes together. Check the model manifest and its files, Ollama, frontend tools, lockfile, cache and compiled UI against the chosen manifest. Optional translation, embeddings and external readers need their own inventories.

## Next acceptance gate

Rehearse in a new disposable directory. Keep the working environment intact. Copy the matching `projects/offline-lab/pyproject.toml` and `uv.lock` into a clean project folder. Use the verified tools and wheelhouse. The CI requirements have different pins.

From the disposable project, with `UV_TOOL`, `PYTHON_RUNTIME` and `WHEELHOUSE` set to absolute paths for the verified uv executable, interpreter and wheels, use these commands.

```sh
"$UV_TOOL" --no-config export --offline --frozen --no-emit-project --format requirements-txt --output-file requirements.lock.txt
"$UV_TOOL" --no-config venv --offline --python "$PYTHON_RUNTIME" .venv
"$UV_TOOL" --no-config pip sync --offline --no-index --require-hashes --find-links "$WHEELHOUSE" --python .venv/bin/python requirements.lock.txt
"$UV_TOOL" --no-config sync --offline --frozen --no-index --find-links "$WHEELHOUSE" --python "$PYTHON_RUNTIME"
```

The first sync installs the locked wheels into the empty environment. The second checks the frozen project. See the [rehearsal record](M7_OFFLINE_REHEARSAL.md) for isolation and fixture details. Check the UI, local search and inference while disconnected. A successful inventory alone cannot establish [clean Mac readiness](TARGET_M1_ACCEPTANCE.md).

## Release-hardening tool update

For PDF extraction, verify the separately staged pypdf wheel. Install offline without dependencies into a fresh temporary target. Test it, retain the previous `python/index-tools` directory and restart after switching. Avoid mixing versions. Without the adapter, PDF results may contain only metadata.

For the frontend, use the versions in `frontend/.node-version` and `frontend/package.json`. This revision pairs Node 22.23.5 with qualified npm 11.21.2. On a provisioned Apple Silicon Mac, `make ui-build` uses the staged wrappers. Check the reviewed archives and the five components in `config/npm-toolchain-components.json` if verification fails. Keep the original component filenames beside the npm archive.

## Temporary Picomatch build restriction

Check `expires_at` in `config/picomatch-mitigation-review.json` before building. Changed inputs or expired reviews require revalidation. The build driver enforces the reviewed restriction on parenthesized glob patterns. Direct npm commands bypass that check.

For an online preparation run, start at the checkout root with the pinned Node on PATH. Use a new directory for each rehearsal.

```sh
WORK="$(mktemp -d)" || exit 1
python3 scripts/build_ui.py --online --work-dir "$WORK/online" --cache "$WORK/cache" --review-mode review --review-mode screen-review
```

Keep the qualified archive and populated cache together. After the online preparation succeeds, disconnect and run in the same shell.

```sh
python3 scripts/build_ui.py --work-dir "$WORK/offline" --cache "$WORK/cache" --npm-archive "$WORK/online/npm-qualified.tar"
```

Keep the build separate until you verify the output. Review the [build controls](product/evidence/br02/picomatch-mitigation/README.md) and [hardening record](M7_RELEASE_HARDENING.md) before replacing a working bundle.
