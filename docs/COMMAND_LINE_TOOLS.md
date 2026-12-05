# Git and Make setup on a new Mac

Use this before building OFFLINE-KIT or running its `make` commands. Apple
Command Line Tools provide Git and Make; the prebuilt browser UI and Bash eject
command do not require them. You do not need to install the full Xcode app.

## One check, without Make

With the SSD unlocked, run:

```sh
bash /Volumes/OFFLINE-KIT/offline-kit/bootstrap.sh developer-tools
```

Use your actual checkout path if different. `READY` means the selected Git and
Make executables both work. Otherwise, the check explains how to select an
existing installation or install the tools. It returns 1 until tools are ready.
The check performs no download, installation, administrator action or settings
change. `bash bootstrap.sh plan` and `doctor` also report missing tools;
`setup-online` stops with guidance before network access or workspace changes.

Apple's `/usr/bin/git` and `/usr/bin/make` launchers can exist before the tools
are installed. Finding those files is not proof of readiness. Invoking `make`
on that Mac can trigger Apple's prompt before OFFLINE-KIT code runs, so start
with the Bash command above.

## Install offline from the SSD

When the SSD Python verifier works, the check selects a reviewed provisioning
profile compatible with the actual macOS version and architecture, verifies the
staged CLT file's hash and recorded Apple-signature provenance, and prints its
folder and filename. This verifies the installer, not every inventory artifact.
It refuses missing, modified, symlinked or incompatible installer files.

1. In Finder, press **Command-Shift-G** and paste the printed folder.
2. Open the named `.dmg`, then locate **Command Line Tools.pkg** inside it.
3. Before installing, open Terminal, type `pkgutil --check-signature ` (with a
   trailing space), drag the mounted package into Terminal, and press Return.
   Require **signed Apple Software**. Stop if verification fails.
4. Double-click the package. Follow Apple's installer, accept its license and
   enter your Mac administrator password when requested. Keep networking
   disconnected during offline acceptance. Do not bypass any signature or
   compatibility rejection.
5. Rerun the Bash readiness check. Then record:

   ```sh
   xcode-select -p
   pkgutil --pkg-info=com.apple.pkg.CLTools_Executables
   git --version
   make --version
   ```

For the confirmed M1/macOS 27.2 profile, the reviewed image is
`installers/staged/Command_Line_Tools_27.2.dmg`. The older CLT 26.6 image must
not be used on macOS 27.2. Do not choose an installer solely by its filename;
use the compatible profile and recorded verification.

If the SSD Python verifier is unavailable, follow [offline rebuild verification](OFFLINE_REBUILD.md)
to restore a working verifier before trusting a staged file, or use Apple's online
method below. An inability to verify is not permission to skip verification.

## Download and install on this Mac

If no compatible verified installer is staged, connect to the internet and run:

```sh
xcode-select --install
```

In Apple's dialog, click **Install**, accept the license and wait for **Done**.
This downloads software and installs it on the Mac; it is an online provisioning
step, not part of a disconnected acceptance run. Then rerun the Bash readiness
check. OFFLINE-KIT never runs this download command automatically.

If Apple's dialog cannot provide a package, sign in to
[Apple Developer Downloads](https://developer.apple.com/download/all/?q=Command%20Line%20Tools),
search for **Command Line Tools**, and choose a version compatible with your
current macOS. See [Apple's installation instructions](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools)
for package compatibility and installation. Stage and verify that exact package
separately if you need to repeat the installation offline on another Mac.

## Installed, but no active developer directory

If `/Library/Developer/CommandLineTools` contains a complete installation:

```sh
sudo xcode-select --switch /Library/Developer/CommandLineTools
```

Enter your Mac administrator password; Terminal displays no characters while
you type. For full Xcode, select it in **Xcode → Settings → Locations** instead.
Rerun the Bash readiness check. An empty or partial directory needs a compatible
installer; selecting it does not repair it. See
[Apple's selection guidance](https://developer.apple.com/documentation/xcode/configuring-command-line-tools-settings).

After a macOS upgrade, rerun the check and review tool compatibility. A working
Git/Make check establishes command readiness, not full SDK compatibility or a
successful offline rebuild.
