# Library reference review — 2026-11-18

The live local UI was compared with the supplied Library reference at a desktop
browser viewport. The reference state was reproduced with **Repos** selected
and **Personal projects** selected in **Repository ownership**.

## Review outcome

- The actual app showed the same Library hierarchy: title and supporting text,
  local search, category filters, Kiwix archive import, readiness/source/owner
  filters, item count, three-column item cards, and the selected-item panel.
- The reference state contained five personal repository items. The actual
  catalog showed five items and offered **All repositories**, **Personal
  projects**, and **Reference repositories**, with **Reset filters**.
- The first review found the desktop sidebar 10 CSS pixels wider and the page
  content 10 CSS pixels lower than the reference. The sidebar is now 190 px and
  desktop top padding is 30 px. The Repos description now explains the ownership
  filter and that opening a file never runs its code. Other categories retain
  the general Library description.
- Existing all-tab browser evidence covers 320–1536 px and reports no
  horizontal overflow. The live desktop review confirmed the updated Library
  layout and controls.
- The screen-spec Chat persistence TBD was stale: local history and deletion
  behavior are implemented under the approved 90-day retention contract. The
  screen spec now points to that contract. Optional app-specific integration
  work remains separately listed in [App integration contracts](APP_INTEGRATIONS.md).

## M1 UI bundle check

`make ui-build` passed using the locked offline frontend toolchain. The refreshed
archive is 423,184 bytes with SHA-256
`4d1809eb6aaf11ce2d4cefc90b0c4d82b884c2d92a9d15593a9367eee2954f5d`. Its 12
regular files have safe relative paths and retain the bundled font/license
notices. Both provisioning manifests reference this exact hash; the bundle
declares architecture `any` and minimum macOS 14.0, so it is compatible with
the recorded arm64 M1/macOS 27.2 target profile.

The full Python suite passed **453 tests**. `bash -n bootstrap.sh`, `make plan`,
and `make content-plan PROFILE=starter` also passed. The isolated M1 bundle plan
reported `READY ui-bundle` for macOS 27.2.

The UI bundle entry independently passes the M1 profile/hash check. The full
M1 manifest plan still stops on unrelated pre-existing VLC OpenPGP signature
metadata that the current provisioning checker does not accept; this does not
change the UI bundle result. No install or app launch was performed on the
target M1, so this confirms package integrity and declared compatibility rather
than a new native-M1 launch check.
