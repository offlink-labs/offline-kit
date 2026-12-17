# Develop and document Offline Kit

Read [AGENTS.md](../AGENTS.md), the [specification](SPEC.md) and the [architecture](architecture.md). Choose a small change with an observable result and link its issue. Work on a feature branch with synthetic data. Keep credentials, personal paths, private documents and downloaded artifacts out of commits.

## Workflow

State which device, OS and dependencies the change affects. Describe network access and disk writes. Use neutral agent authorship for this workspace and verify the approved GitHub account before repository activity. Follow the project’s review and publishing requirements.

## Run checks on disposable development data

Run applicable baseline and subsystem checks from the checkout.

```sh
python3 -m unittest discover -s tests -v
bash -n bootstrap.sh
make plan
make content-plan PROFILE=starter
```

Record actual outcomes, skips and failures. Use [specialist procedures](testing.md) for hardware measurements, model evaluation, media and maps. Keep fault tests away from the working drive.

## Build the website and offline handbook

Use the Node version in `frontend/.node-version` and the qualified npm CLI from the reviewed toolchain. Set NPM_CLI to its absolute `bin/npm-cli.js` path. From docs/site, run:

```sh
node "$NPM_CLI" ci --offline --ignore-scripts --no-audit --no-fund
node "$NPM_CLI" run build
node "$NPM_CLI" run preview -- --host 127.0.0.1
```

An offline install requires the populated dependency cache. If dependencies are missing, prepare them in an explicitly online build. The output belongs under /docs/ on the web server. Set Astro’s production site origin when deploying to generate a sitemap.

Edit the sources listed in `docs/site/prepare.py`. Preserve legacy routes and fragments when consolidating pages. Check that required links remain clickable after generation.

From the checkout root, choose a fresh output directory.

```sh
make manual MANUAL_OUTPUT=/private/tmp/offline-kit-manual-review
python3 tests/ui/check_packaged_manual.py /private/tmp/offline-kit-manual-review
python3 tests/ui/test_manual_release_gate.py -v
```

The browser checks require Chrome and Python Playwright. Open the generated index.html directly to test offline navigation and search. The packager checks the extracted handbook before publication. Keep the reference-file allowlist aligned with packaged links. Links labelled
“source file” open or download the exact supporting file in both editions; open
Markdown attachments in a text editor. Their relative links refer to repository
paths. References labelled “repository-only” require a source checkout and show
its relative path. Required task inputs belong in the attachment allowlist or
page map, so readers can obtain them without a network connection.

## Good PR contents

Explain the user-visible change, affected issue, tests and observed results. Include failure behavior, offline evidence and remaining limitations. Distinguish fixture checks from physical-device acceptance. Cite third-party source and license records where relevant.

Apply the OFFLINK writing tone to user guidance. Give the action, expected result and useful recovery step. Keep instructions in one maintained source for both editions.

Original code uses [AGPL-3.0-only](../LICENSE). Components retain their [own terms](../THIRD_PARTY_NOTICES.md). Review [privacy](privacy.md) before sharing evidence.

## Add a Mac application

Define its capability, fixed app key, supported file types and expected user/system
Applications locations. Add allowlisted bundle detection and a typed handoff with
fixtures for installed, missing, invalid-path and launch-failure cases. The UI
supplies a catalog ID and fixed app key; the server resolves and revalidates the
file, mount and application. Keep same-origin/CSRF checks and fixed Launch Services
arguments. Never construct a shell command from file metadata.

Add the name, description, publisher/download URLs, license and dated source-review
evidence to `config/app-metadata.json`. For a bundled macOS app, record that status
rather than inventing a download. Associate staged installers by `app_id` in the
provisioning manifest; filenames do not establish compatibility. Record exact
version, architecture, minimum macOS, source, license, local hash and available
publisher verification. Keep staged artifacts in `installers/staged/`, out of Git.
Staging must not execute an installer or silently install runtime assets.

Run the local completeness and fixture checks:

```sh
python3 scripts/validate_app_metadata.py
python3 -m unittest discover -s tests -p test_app_metadata.py -v
```

Completeness validation does not verify a downloaded binary. Install only through
an explicitly chosen macOS flow with normal security prompts, then refresh app
readiness. Test open, relevant save/write behavior, missing/failed launch guidance
and disconnected use on the target Mac. Record app/OS versions and distinguish
mocked launches from actual acceptance. Preserve the selected source on failures.
The [handoff contract and evidence](ui/APP_INTEGRATIONS.reference.md) retains the
implementation boundaries and earlier results.
