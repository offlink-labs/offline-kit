# M7 step 1 — M1 provisioning inventory

Started 2026-11-13, after M6 merged in PR #24. This slice covers the installer
inventory and compatibility gate for U13 / SPEC section 10.1. Clean installation,
offline environment reconstruction, backup/restore and release acceptance are
subsequent M7 work.

## Plan before implementation

1. Confirm the target M1's exact macOS version before choosing installers.
   The development M5's 26.4.1 must not stand in for it.
2. Reassess the staged Python installer using native Apple verification outside
   the restricted tool sandbox. Record both the old failure and the new result.
3. Inventory the existing signed Apple Command Line Tools image containing Git.
   Enforce its macOS 26.2 inclusive to 27.0 exclusive compatibility interval.
   Do not label a macOS 14+ inventory universally ready using that image.
4. Maintain a complete compatible profile with pinned tools, Python, both
   dependency caches/locks, the compiled UI and all required model components.
   Keep the broad baseline and custom Python runtime profiles explicit.
5. Extend the read-only provisioning gate with optional upper bounds and an
   explicit actual-macOS check; preserve existing CLI behavior for old profiles.
   Test boundary versions and invalid ranges on a disposable fake SSD before
   verifying staged bytes on the real SSD.

Planned files: `config/provisioning*.json`, `scripts/provision.py`,
`tests/test_provision.py`, this record, `OFFLINE_REBUILD.md`,
`TARGET_M1_ACCEPTANCE.md`, `TARGET_M5_ACCEPTANCE.md`, `IMPLEMENTATION_PLAN.md`
and README links where needed.

Checks: provisioning fixture tests, staged-artifact verification, full Python
suite, `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`.
These establish inventory readiness, not clean-M1 recovery. No app installation,
runtime compilation or frontend build is required to inspect the existing bytes.
The main risk is accepting an artifact on an unsupported OS; fail closed rather
than bypassing Apple assessment or extrapolating development-host evidence.

## Results

**Step 1 complete for the baseline M1 inventory:** 13/13 required artifacts
pass the read-only gate for macOS 27.2. Both installer blockers are resolved for
that profile. M7 is still in progress; nothing was installed or rebuilt.

### Confirmed target and profile

The user confirmed on 2026-11-13: MacBook Air (M1, 2020), Apple M1, 8 GB,
Golden Gate 27.2. `config/provisioning-m1.json` records this report and a
conservative target interval of 27.2 inclusive to 28.0 exclusive. It records
13 artifacts plus project-definition and model components. This inventory
uses the already staged arm64 CPython 3.12.16 runtime, whose bundled libraries
require macOS 26.0. The M6 user-reported functional pass supports use of this
runtime on the M1; a clean reconstruction remains the next gate.

### Git blocker resolved

The old CLT 26.6 image remains valid only for macOS 26.2–26.x and is retained
in the M5 runtime subset. It must not provision this M1.

Apple's authenticated [Developer Downloads](https://developer.apple.com/download/all/?q=Command%20Line%20Tools)
listed stable Command Line Tools 27.2, released October 29, 2026, at 501.27 MB.
The user explicitly approved its download and verification. Downloaded the
[full standalone DMG](https://download.developer.apple.com/Developer_Tools/Command_Line_Tools_27.2/Command_Line_Tools_27.2.dmg)
and copied it to `installers/staged/Command_Line_Tools_27.2.dmg` without replacing
an existing file. The Downloads original is retained.

- Exact size: **525,624,448 bytes** (the Apple listing uses MB for approximately
  501.27 MiB).
- Source and staged local SHA-256:
  `5e271ed712b55dff1125b5885a6edd91d8a3d20b0c389baac519329a43dd6ec0`.
  Apple did not publish this digest; authenticity comes from the package signature.
- `hdiutil verify`: **VALID**.
- Read-only-mounted `Command Line Tools.pkg`, assessed outside the restricted
  tool sandbox: `pkgutil --check-signature` reports **signed Apple Software**;
  `spctl --assess --type install --verbose=4` reports **accepted / Apple Installer**.
- Signing leaf certificate SHA-256:
  `e074d204ac2498e9dc904a7bc7ced8464119b79d05668028920583b1e896ebb4`.
- Signed Distribution declares **arm64, macOS 26.6 inclusive to 28.0 exclusive**.
  It has no preexisting CLT receipt requirement. The M1's 27.2 is covered.
- Executables receipt: `com.apple.pkg.CLTools_Executables`, version
  `27.2.0.0.1792721180`. BOM contains Git, git-shell and git-core/HTTPS helpers.
- The package contains its license; installation will require user license
  acceptance and root authorization. The verification image was detached.

No package was installed. No Git execution on the M1 is claimed. The exact Apple
Git version will be recorded from the installed tool during the clean rebuild.
The older Software Update cache is not a substitute for this full installer.

### Python blocker resolved

The original official [Python 3.12.10 universal2 package](https://www.python.org/downloads/release/python-31210/)
retains SHA-256
`8373e58da4ea146b3eb1c1f9834f19a319440b6b679b06050b1f9ee3237aa8e4`.
Its previously recorded Python.org Sigstore verification remains unchanged.
The invalid-signature/internal-Code-Signing failures reproduce inside the
restricted tool sandbox. Native read-only reassessment outside it succeeds:

- `pkgutil --check-signature installers/staged/python-3.12.10-macos11.pkg`:
  trusted **Developer ID Installer: Python Software Foundation (BMM5U3QVKW)**,
  trusted Apple notarization and timestamp **2025-04-08 13:06:14 UTC**.
- `spctl --assess --type install --verbose=4 installers/staged/python-3.12.10-macos11.pkg`:
  **exit 0, accepted, source=Notarized Developer ID**.
- PSF certificate SHA-256:
  `c1a8fb2b4668d1ba221bc2a84de43edaa715c8fb85e320f478861acece5b8588`.

The baseline manifest now records this assessment and the package's universal
architecture, and removes the obsolete blocker. No quarantine/security setting
was bypassed, no replacement was fetched, and the package was not installed.
It remains a reviewed fallback; the M1 profile uses the newer existing 3.12.16
SSD runtime with its source provenance, bundled libraries and notices.

### Dependency inventory completed

The staged Node 22.12.0 archive bundles npm 10.9.0, while the frontend pins
11.6.2. Fetched the pinned **npm 11.6.2** CLI from the
[official registry record](https://registry.npmjs.org/npm/11.6.2), bounded to
20 MiB; actual transfer **2,663,834 bytes**. The system TLS trust store was used
without disabling certificate verification. The downloaded package was read
for version, license and engine metadata; it was not executed.

- Staged path: `installers/staged/npm-11.6.2.tgz`.
- Local SHA-256: `585f95094ee5cb2788ee11d90f2a518a7c9ef6e083fa141d0b63ca3383675a20`.
- Published SHA-512 integrity, verified against the exact tarball:
  `sha512-7iKzNfy8lWYs3zq4oFPa8EXZz5xt9gQNKJZau3B1ErLBb6bF7sBJ00x09485DOvRT2l5Gerbl3VlZNT57MxJVA==`.
- Artistic-2.0 with bundled notices; Node requirement `^20.17.0 || >=22.9.0`
  is satisfied by the staged Node 22.12.0.

The Python wheelhouse has all 15 third-party wheels matching the operational
`offline-lab` lock, including FastAPI/Uvicorn. Project definitions are now hashed
alongside their locks. The unchanged static UI hash matches the final M6 archive.
Optional adapters/readers and the differently pinned CI/test Python environment
are explicitly outside this baseline inventory; see [OFFLINE_REBUILD.md](OFFLINE_REBUILD.md).

### Verification and next step

- Focused fake-SSD provisioning suite: **18 tests passed**. Covers inclusive
  minimum/exclusive maximum boundaries, incompatible actual OS rejection before
  hashing, malformed ranges, legacy CLI compatibility and SHA-512 tampering.
- `python3 scripts/provision.py verify --root . --manifest config/provisioning-m1.json --macos-version 27.2`:
  **13/13 READY, exit 0**. This checks the reported target from the development M5.
- `python3 -m unittest discover -s tests -v`: **190 tests passed in 23.428s**
  on the development host, including the 18 provisioning tests. Existing FastAPI
  startup-event deprecation warnings were non-failing.
- `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`,
  and `git diff --check`: **passed**. Planning performed no downloads.
- M5 subset with `--macos-version 26.4.1`: **5/5 READY**. The same subset with
  `--macos-version 27.2`: **exit 2 before hashing**, as intended.
- Broad baseline `plan`: **11/12 READY**, with only its generic macOS 14+ Git
  entry blocked. This does not invalidate the separate complete M1 profile.
- Independent code and final inventory/document review found no actionable issue.

Side effects were limited to source/docs changes on `codex/m7-m1-provisioning`,
temporary fixture/verification files, the approved Apple installer download/copy,
and the small verified npm CLI plus registry metadata on the SSD. No host apps
were installed, working environments replaced, services stopped, or disk settings
changed. No frontend/runtime build ran, and no commit, push or merge was made.

Next: review this slice, then rehearse a clean offline reconstruction in disposable
paths using the staged tools and exact operational locks, before installing host
tools on the M1. Do not replace the working SSD virtual environment. Repeat native
installer assessment on the target before installation. Backup/restore, alternate
mount/user, physical remount, performance and release evidence remain M7 work.


## Subsequent offline rehearsal

The user authorized step 2, and the [disposable offline reconstruction](M7_OFFLINE_REHEARSAL.md)
passed on the development M5. It corrected the empty-cache Python procedure,
reproduced the frontend byte-for-byte, and passed real local cited Chat from
reconstructed components. Host installation and final M1 acceptance remain open.
