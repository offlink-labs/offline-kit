# M7 developer-tools setup follow-up

Recorded 2026-11-14. See [results.json](results.json) for commands, source hashes,
validation scope and the user-reported M1 results. The [setup guide](../../COMMAND_LINE_TOOLS.md)
is the user-facing entry point; [target acceptance](../../TARGET_M1_ACCEPTANCE.md)
records the successful M1 CLT installation and 13/13 inventory verification.

The first-run error was caused by absent developer tools despite Apple Git/Make
launchers existing. The new Bash readiness check avoids those launchers, tests
selected binaries, and gives verified offline or explicit online next steps.
Missing tools stop online setup before network access or workspace mutation.
No installation is performed automatically.

Development M5: **287 tests passed, zero skips**, under OS network denial;
13 new fixture tests also passed after final wording polish. Missing/unselected,
partial/broken, ready, non-macOS, unsupported version/architecture, corrupt/missing
or symlinked installer, malformed metadata and early setup refusal are covered.
Native installed-tool readiness and staged selection for both declared profiles
passed without changing tools or installing packages. Shell, planning, release
metadata guards and diff checks passed.

M1: **user reported CLT installed, inventory 13/13, Git and Make working**.
Exact installed tool versions were not provided. The new helper itself has not
yet been run by the user on the M1. This closes the CLT blocker, not full M7.
Hosted CI subsequently passed for committed head
`75f0943aba7884aa57929ce6fb3f9a18b9b23132` on 2026-11-14; see
[hosted-ci.json](hosted-ci.json). Both push and PR runs passed with no failures
or code fixes needed:

- [Linux/macOS tests and rollback](https://github.com/offlink-studio/offline-kit/actions/runs/43611900134):
  macOS 287 passed, zero skips (9.653s); Linux 284 passed, three expected macOS-only
  skips (7.948s). Release/license guards, shell syntax and read-only plans passed.
- [Frontend build](https://github.com/offlink-studio/offline-kit/actions/runs/43611900057):
  verified npm preparation, locked install, TypeScript/Vite and notices passed.
- [Dependency advisories](https://github.com/offlink-studio/offline-kit/actions/runs/43611900047):
  passed with the existing two exact-build applicability reviews retained.

This evidence is added in a documentation-only commit. Its final run links are
saved in PR #25's description after rerunning checks. The remaining M1 hardware
gates are unchanged; the PR stays private and unmerged.
