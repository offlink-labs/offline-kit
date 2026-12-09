# Getting started

This guide takes you from a fresh checkout to the OFFLINE-KIT browser app on a compatible Mac.

## What you need

- An Apple Silicon Mac running macOS 14 or later.
- A dedicated external SSD. Setup expects the working copy to live somewhere below `/Volumes/<drive-name>`.
- An internet connection for the initial software and model setup.
- Enough free SSD space for the runtime, local AI models, and any content packs you choose to add. The two default models use about 2.7 GB in total; the starter content profile is optional.

OFFLINE-KIT is designed for a portable SSD workspace. It is not a one-click Mac app, and setup installs host tools on macOS. Use a drive dedicated to this workspace. Formatting erases the selected disk; skip formatting if the drive already has a suitable filesystem and back up anything you need.

## 1. Prepare the SSD

If the drive is new or you intend to erase it, use Disk Utility to format the external drive as **APFS (Encrypted)** with the name `OFFLINE-KIT`. Confirm that Disk Utility has selected the external physical disk before erasing.

After mounting, the drive should appear at:

```text
/Volumes/OFFLINE-KIT
```

## 2. Put the project on the SSD

Download the source archive or release bundle, extract it, and place the project folder on the SSD as:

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

This is a read-only check. It reports the Mac, available tools, and what online setup would install. If the selected Apple Command Line Tools are missing, check without invoking Make:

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

Setup uses Homebrew for missing host tools and asks before installing Homebrew. It also installs VS Code if neither VS Code nor Cursor is already present. It creates runtime folders on the SSD, sets up the Python sample environment, starts the local Ollama service, downloads `gemma3:1b` and `qwen2.5-coder:3b`, then checks local inference. It does not install the large optional knowledge archives.

## 5. Open the app

Start the browser app:

```sh
bash scripts/serve_ui_offline.sh
```

Open [http://127.0.0.1:8011/](http://127.0.0.1:8011/) in your browser. Browser access requires username `kit` and the password printed in the launch terminal. The password changes each time the UI server restarts. The app is served from your Mac; it is not a public website. Home, Search, Library, Download, and Settings are available. UI Chat uses the local Ollama model with eligible indexed sources.

Press **Ctrl-C** in the Terminal window to stop the browser app.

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

- If setup says the checkout is not under `/Volumes`, move the project folder onto the mounted external SSD and rerun it.
- If `make` prompts you to install developer tools, stop and follow the output of `bash bootstrap.sh developer-tools`.
- If Chat is unavailable, the rest of the browser app may still work. See [automated offline Ollama setup](docs/OLLAMA_OFFLINE_SETUP.md).
- Setup and runtime are currently targeted at Apple Silicon Macs on macOS 14 or later. Other hardware and operating systems are not covered by this alpha path.
- The local index can include text from files you add. Keep the SSD encrypted and review the technical guide's indexing limits before indexing personal files.
- Offline coverage depends on what you install beforehand. Content freshness, completeness, and retrieval quality vary; test the exact material you need before relying on it.

For the full setup, recovery, privacy, portability, and feature details, see [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md) and the linked project documentation.

## Questions and recommendations

Email us at [support@offlinekit.org](mailto:support@offlinekit.org).
