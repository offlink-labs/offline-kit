# Getting started

This guide takes you from a fresh checkout to the OFFLINE-KIT browser app on a compatible Mac.

## Alpha.6 RC1 physical test build

From the folder containing both supplied files, run `shasum -a 256 -c offline-kit-alpha6-rc1.tar.gz.sha256`. Stop if verification fails. Extract the verified archive into an empty folder. Keep your earlier installation intact. See the [candidate notes](docs/releases/v0.1.0-alpha.6-rc.1.md).

## What you need

- An Apple Silicon Mac running macOS 14 or later.
- A dedicated external SSD or USB flash drive formatted as APFS (encryption recommended). Setup expects the working copy to live somewhere below `/Volumes/<drive-name>`.
- An internet connection for the initial software and model setup.
- Enough free SSD space for the runtime, local AI models, and any content packs you choose to add. The two default models use about 2.7 GB in total; the starter content profile is optional.

OFFLINE-KIT is designed for a portable SSD workspace. It is not a one-click Mac app, and setup installs host tools on macOS. Use a drive dedicated to this workspace. Formatting erases the selected disk; skip formatting if the drive already has a suitable filesystem and back up anything you need.

## 1. Prepare the SSD

FAT32 and exFAT are not supported. Check the existing format with `diskutil info /Volumes/OFFLINE-KIT`. Back up all files before formatting. If the drive is new or you intend to erase it, use Disk Utility to format the external drive as **APFS (Encrypted)** with the name `OFFLINE-KIT`. Confirm that Disk Utility has selected the external physical disk before erasing.

After mounting, the drive should appear at:

```text
/Volumes/OFFLINE-KIT
```

## 2. Put the project on the SSD

Download the named setup archive under Assets on the [GitHub release page](https://github.com/offlink-labs/offline-kit/releases). Extract it into an empty folder on the SSD. These instructions use this example location:

```text
/Volumes/OFFLINE-KIT/offline-kit
```

The folder should contain `bootstrap.sh`, `Makefile`, `scripts/`, and `frontend/dist/`. A clean source clone does not include all runtime dependencies, model weights or a compiled UI. Stage a verified bundle or follow the [UI build instructions](docs/ui/TECHNICAL_ARCHITECTURE.md) and [offline rebuild guide](docs/OFFLINE_REBUILD.md); the normal launcher does not build the UI. Keep the folder name `offline-kit`; commands below use that path.

## 3. Check the setup plan

Open Terminal and run:

```sh
cd /Volumes/OFFLINE-KIT/offline-kit
bash bootstrap.sh plan
```

Complete the online setup in step 4 before running library, content, or indexing Make targets. Those commands use the provisioned Python when available.

This read-only plan reports the Mac, available tools, and what online setup would install. Run it from the external drive to check the volume metadata. Resolve any storage errors before continuing, then run `bash bootstrap.sh storage-check` to test permissions and links using temporary files. If the selected Apple Command Line Tools are missing, check without invoking Make:

```sh
bash bootstrap.sh developer-tools
```

Follow the instructions it prints, then rerun the plan. The online setup requires working Git and Make from Apple's Command Line Tools.

## 4. Set up the local runtime

When you are ready to install the listed tools and download the two default models:

```sh
bash bootstrap.sh setup-online
make doctor
```

Offline Kit uses its own loopback Ollama endpoint on port 11435. An existing Ollama desktop service on port 11434 can remain running. If port 11435 is occupied, setup stops without terminating any unrelated service.

Setup uses Homebrew for missing host tools and asks before installing Homebrew. It also installs VS Code if neither VS Code nor Cursor is already present. It creates runtime folders on the SSD, sets up the Python sample environment, starts the local Ollama service, downloads `gemma3:1b` and `qwen2.5-coder:3b`, then checks local inference. It does not install the large optional knowledge archives.

## 5. Open the app

Start the browser app:

```sh
bash scripts/serve_ui_offline.sh
```

Leave Terminal open. When launched interactively in Terminal, the app opens in your default browser after the local server is ready. If no browser opens, use the printed address (usually [http://127.0.0.1:8011/](http://127.0.0.1:8011/)). Select **Search** to try the sample library. The app is served from your Mac; it is not a public website. Home, Search, Library, Download, and Settings are available. Search, Library, and Chat share offline artist, author, and book passage lookups. Other Chat questions use the local Ollama model with eligible indexed sources.

Your kit includes two introductory exercises. Start with [Start Here](knowledge/START_HERE.md). Go straight to **Find your platform** and search for **Moonberry Express** in the app. Then try [Add Your First File](knowledge/ADD_YOUR_FIRST_FILE.md) with something of your own.

Press **Ctrl-C** in the Terminal window to stop the browser app.

To start without opening a browser, run `OFFLINE_KIT_NO_BROWSER=1 bash scripts/serve_ui_offline.sh`. Redirected/noninteractive launches and private login-FD handoffs do not open a browser. Direct CLI users can also pass `--no-browser` to `python -m offline_kit.cli_server`. Existing authentication still applies; credentials are never placed in the opened URL.

## 6. Add optional starter content

Review the starter pack plan before downloading anything:

```sh
make content-plan PROFILE=starter
```

If the sources and storage estimate look right, install the pack and refresh the local index:

```sh
make content-install PROFILE=starter MAX_GB=2
make index
```

Downloads are opt-in. See `make content-list` for available profiles and `make content-status PROFILE=starter` to check the local pack. For a different pack, review its plan before installing.

## 7. Try it without internet

After the software, models, and any selected content are installed, disconnect Wi-Fi and reopen the app. First use Search with a phrase from indexed content and inspect a matching passage. Then open Chat, confirm the local model is ready, and ask a question answered by that passage. Without matching eligible content, Chat can refuse with “No matching catalog content found”; that does not by itself mean model setup failed. `make chat` provides ordinary CLI model chat without catalog retrieval. UI Chat answers cite retrieved local material; unsupported content may not be indexed or answerable.

To stop the local services and safely eject the SSD:

```sh
cd ~
bash /Volumes/OFFLINE-KIT/offline-kit/scripts/eject_offline.sh
```

Wait for the terminal to report **Safe to unplug** before removing the drive.

## Troubleshooting and limits

See [Common onboarding issues](docs/onboarding/TROUBLESHOOTING.md), [Storage compatibility](docs/onboarding/STORAGE_COMPATIBILITY.md), and the [first-run checklist](docs/onboarding/FIRST_RUN_CHECKLIST.md).

- If setup says the checkout is not under `/Volumes`, move the project folder onto the mounted external SSD and rerun it.
- If `make` prompts you to install developer tools, stop and follow the output of `bash bootstrap.sh developer-tools`.
- If Chat is unavailable, the rest of the browser app may still work. See [automated offline Ollama setup](docs/OLLAMA_OFFLINE_SETUP.md).
- Setup and runtime are currently targeted at Apple Silicon Macs on macOS 14 or later. Other hardware and operating systems are not covered by this alpha path.
- The local index can include text from files you add. Keep the SSD encrypted and review the technical guide's indexing limits before indexing personal files.
- Offline coverage depends on what you install beforehand. Content freshness, completeness, and retrieval quality vary; test the exact material you need before relying on it.

For the full setup, recovery, privacy, portability, and feature details, see [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) and the linked project documentation.

## Questions and recommendations

Email us at [support@offlinekit.org](mailto:support@offlinekit.org).

## Take a map offline

In **Library → Maps**, choose **Custom area** on the world map. Search for a place or enter coordinates, frame the area, check its size and choose **Download and install**. Follow the [custom map guide](docs/maps/CUSTOM_AREAS.md) to verify it after disconnecting.
