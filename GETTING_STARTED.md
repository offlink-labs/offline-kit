# Get started with Offline Kit

If you’ve used this drive on this Mac before, unlock it and [open the app](#5-open-the-app). On a different Mac, [check the runtime first](docs/OFFLINE_REBUILD.md#alternate-paths-and-accounts).

For a new kit, stay online through setup. Before you disconnect, you’ll find a sample train ticket. Then you’ll look it up again offline.

## What you need

- An Apple Silicon Mac running macOS 14 or later.
- A writable external SSD or USB flash drive formatted as APFS. We recommend encryption. An SSD usually handles indexing faster.
- About 2.7 GB for the two default models, plus room for the extracted kit, Python, caches, index and any content you choose.
- Apple Command Line Tools for online setup. You can check for them before using Make.

## 1. Prepare the SSD

Connect and unlock your drive. In Finder, check its name and available space. These examples use a drive called `OFFLINE-KIT`. Substitute your drive’s name and keep the quotes around paths with spaces.

```sh
diskutil info "/Volumes/OFFLINE-KIT"
```

If the format is APFS and you can write to the drive, keep it as it is. FAT32 and exFAT lack features the kit needs for private files and links.

**Erasing a drive destroys its contents.** If the format is incompatible, use a different APFS drive or verify a separate backup first. Only if you intend to erase the drive, open Disk Utility, choose **View → Show All Devices** and identify the external disk by name and capacity. Choose GUID Partition Map and APFS (Encrypted). Keep the password somewhere safe.

## 2. Put the project on the SSD

Under **Assets** on the [Alpha.5 release page](https://github.com/offlink-labs/offline-kit/releases/tag/v0.1.0-alpha.5), download `offline-kit-alpha5.tar.gz` and its `.sha256` file into the same folder. The automatic source archives omit the built interface.

In Terminal, open the download folder and check the archive. For files saved in Downloads, use the following commands.

```sh
cd ~/Downloads
shasum -a 256 -c offline-kit-alpha5.tar.gz.sha256
```

Wait for **OK**. If the check fails, stop and download both files again. Extract the verified archive into an empty folder on the external drive. Keep any earlier installation separate. For an Alpha.4 upgrade, follow the [upgrade and rollback instructions](docs/releases/v0.1.0-alpha.5.md#optional-upgrade-from-alpha4) in the release notes.

Find the folder containing `bootstrap.sh`, `Makefile`, `scripts/` and `frontend/dist/index.html`. Use that folder for the remaining commands.

## 3. Check the setup plan

```sh
cd "/Volumes/OFFLINE-KIT/offline-kit"
bash bootstrap.sh plan
bash bootstrap.sh developer-tools
bash bootstrap.sh storage-check
```

Read the plan before installing anything. If Git or Make is missing, follow [Set up Git and Make](docs/OFFLINE_REBUILD.md#before-git-or-make-on-a-new-mac) and repeat the check. The storage check creates temporary files to test permissions and links. If it fails, [check the drive](docs/troubleshooting.md#check-the-drive) before continuing.

## 4. Set up the local runtime

Online setup uses Homebrew to install missing tools including Git, uv and Ollama. It asks before installing Homebrew and installs VS Code if it finds neither VS Code nor Cursor. It creates the Python environment on your drive, downloads missing `gemma3:1b` and `qwen2.5-coder:3b` models, tests local inference and indexes the library.

```sh
bash bootstrap.sh setup-online
bash bootstrap.sh doctor
```

Look for **Online setup complete**. If a download stops, [resume setup](docs/troubleshooting.md#resume-setup) in the same folder. Wait for setup to finish before running content or indexing commands.

## 5. Open the app

In Terminal, open the folder containing `bootstrap.sh` on the mounted drive.

```sh
cd "/Volumes/OFFLINE-KIT/offline-kit"
bash scripts/serve_ui_offline.sh
```

Leave Terminal open. Your default browser should open on this Mac. If it doesn’t, open the local address printed in Terminal, usually `http://127.0.0.1:8011/`. The standard launcher opens directly. If you configured password login, use the credentials for that configuration.

The launcher and Python CLI check the same workspace, built interface and local runtime before starting the browser service. Missing interface or runtime files stop startup with a repair message. A missing search index or model allows the recovery tools to open; follow the warning to restore Search or Chat. These checks do not download files.

To leave the browser closed at launch, use `OFFLINE_KIT_NO_BROWSER=1 bash scripts/serve_ui_offline.sh`. The Python CLI also accepts `--no-browser`.

Open **Search**, enter **Moonberry Express** and open **Start Here**. Find the platform number on the ticket. If you can’t find it, [check the catalog](docs/troubleshooting.md#catalog-recovery).

## 6. Add optional starter content

The ticket exercise works without extra packs. To add a pack, open another Terminal window in the kit folder while online. Review the sources and estimated size first.

```sh
make content-plan PROFILE=starter
```

If you want these files, run the following commands with a 2 GB download limit.

```sh
make content-install PROFILE=starter MAX_GB=2
make index
make content-status PROFILE=starter
```

Use `make content-list` to see other profiles. To test a file of your own, copy a short, non-sensitive text file into `knowledge/` and run `make index`. See [Add Your First File](knowledge/ADD_YOUR_FIRST_FILE.md). The index can contain text from those files.

## 7. Try it without internet

1. Turn off Wi-Fi and disconnect Ethernet and any other internet connection.
2. Search for **Moonberry Express** again. Open the [ticket](knowledge/START_HERE.md) in the app and check the platform number.
3. In **Chat**, check that a model is ready. Ask about a fact in an indexed document. Open the citation and compare the answer with the passage. If Chat finds no matching content, [check the source and model separately](docs/troubleshooting.md#check-chat).
4. Try a file you’ll need later. Check that you can read the passage you need, even if the filename already appears in Search.

## Safe shutdown and removal

Press **Control-C** in the launcher window. Close files and any other Terminal windows using the drive. From your home folder, run the eject script using your actual kit path.

```sh
cd ~
bash "/Volumes/OFFLINE-KIT/offline-kit/scripts/eject_offline.sh"
```

Wait for **Safe to unplug**. If the drive is busy, [check what’s still open](docs/troubleshooting.md#eject-a-busy-drive). Reconnect, unlock and open the app again while offline. Check that the ticket is still there.

## Troubleshooting and limits

[Find a setup or search problem](docs/troubleshooting.md), [rebuild a runtime](docs/OFFLINE_REBUILD.md) or [check what a backup includes](docs/RECOVERY.md).

## Take a map offline

While online, open **Library → Maps → Custom area**. Check coverage and size before downloading. [Verify your map offline](docs/maps/CUSTOM_AREAS.md).

## Questions and recommendations

[Review what to include in a support request](docs/troubleshooting.md#make-a-good-bug-report) before emailing [support@offlinekit.org](mailto:support@offlinekit.org).

<a id="alpha6-rc1-physical-test-build"></a>

For an assigned Alpha.6 RC1 trial, use the [candidate notes](docs/releases/v0.1.0-alpha.6-rc.1.md) in `docs/releases/v0.1.0-alpha.6-rc.1.md` and the checksum supplied with that build.
