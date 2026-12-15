# Alpha.4 distribution review · 2026-12-14 ET

**Reject renewed distribution approval for this digest.** This is a technical recommendation for [#16](https://github.com/offlink-labs/offline-kit/issues/16). The existing public prerelease remains unchanged. No manual exceptions or publisher approvals were recorded.

[Release](https://github.com/offlink-labs/offline-kit/releases/tag/v0.1.0-alpha.4) · [Tagged source](https://github.com/offlink-labs/offline-kit/tree/9e4ee54df77c12d867cca53679ab39e86aeee227) · [Machine-readable matrix](acceptance.json) · [Procedure](../../../RELEASE_ACCEPTANCE.md)

Test host was macOS 26.4.1 arm64, Python 3.13.7 and Chrome 159.0.8154.59. Tests used temporary directories. The local published copy of `offline-kit-alpha4.tar.gz` contained 28,504,557 bytes. Archive SHA-256 was `5c92717bc7ce37b2c3f83e7083abe6bb1482573f78577827b9fd1e6c3331409f`. Sidecar SHA-256 was `759f30c77500b55fc0e25bfc8811c34a1b433e7f6c3cd1d7371d7fa11912cc04`. Both matched GitHub asset metadata. The sidecar check returned OK.

## Historical reconciliation

[Alpha.3](https://github.com/offlink-labs/offline-kit/releases/tag/v0.1.0-alpha.3) recorded map and UI checks but left clean installation and ejection unverified. Alpha.4 reports extracted SSD checks with an existing runtime, sample search, Knowledge Index, map selection and downloads. Its reported 1,527 passing tests predate review expiration. Prior results provide context only. No Alpha.3 approval or M1 trial was transferred.

## Checks repeated against Alpha.4

| Check | Expected | Observed | Result |
|---|---|---|---|
| Integrity and source | Exact published bytes and matching tracked inputs | Tagged verifier accepted 1,647 members, including pinned map assets. All 540 tracked members matched the tag byte for byte. Remaining 1,107 members are manual, compiled UI and map assets. Independent build reproduction remains unverified. | Pass for comparison |
| [Source scan](source.json) and archive privacy | No flagged paths, credentials or private members | 1,820 source files checked. Zero archive local-path flags. Additional email pattern inspection found support contacts, third-party attribution, source examples and binary matches. No private keys detected. | Automated pass, human review pending |
| [Notices](https://github.com/offlink-labs/offline-kit/blob/9e4ee54df77c12d867cca53679ab39e86aeee227/THIRD_PARTY_NOTICES.md) | Current distribution and bundled asset descriptions | 269 dependency records and three font notices passed metadata checks. React, scheduler, reader, map, Unicode, font and handbook notices present. Lines 3–5 call the public candidate private. Line 169 names resources/maps/places.sqlite.gz while the [manifest](https://github.com/offlink-labs/offline-kit/blob/9e4ee54df77c12d867cca53679ab39e86aeee227/config/map-gazetteer.json) and archive use maps/packages/gazetteer/natural-earth-5.1.2-5.1.1/places.sqlite. | Fail notice accuracy. Rights review pending |
| [Regression](regression.json) | No errors or unexpected skips | 1,526 passed, one error in test_current_repository_review_binds_all_build_and_test_inputs. Rerun with loopback available eliminated eight sandbox errors. | Fail |
| [OSV](advisories.json) | No raw matches for queried coordinates | 255 public registry queries, zero matches. This scan excludes the separate npm toolchain applicability review. Both [Picomatch](https://github.com/offlink-labs/offline-kit/blob/9e4ee54df77c12d867cca53679ab39e86aeee227/config/picomatch-mitigation-review.json) and [dependency review](https://github.com/offlink-labs/offline-kit/blob/9e4ee54df77c12d867cca53679ab39e86aeee227/config/dependency-advisory-review.json) expired December 13. | Raw lookup passed, build review blocked |
| [Required checks](check-runs.json) | All seven protected release contexts on the exact commit | Only [Packaged manual release gate](https://github.com/offlink-labs/offline-kit/actions/runs/49041131872/job/150847547940) succeeded across two runs. Linux, Intel macOS, UI, advisories, author identity and bundle verification are missing. | Blocked |
| Storage metadata | External APFS accepted. Unsupported or unavailable media rejected | Four [fixture tests](https://github.com/offlink-labs/offline-kit/blob/9e4ee54df77c12d867cca53679ab39e86aeee227/tests/test_onboarding_storage.py) passed including msdos, exfat, hfs and unknown returning SETUP-002. | Simulation passed |
| [Rollback](rollback.json) | Retain history and verify catalog hashes | Fixture upgrade and rollback passed with network calls denied. Corrupt source snapshot rejected. Source manifests omitted from summary. | Simulation passed |
| Offline handbook | Relocated chapters, search and links work without requests | Four chapters, search and 112 local targets passed. Zero HTTP(S) requests or browser failures. | Pass for handbook only |
| Read-only plans | Exit zero | Shell syntax, setup plan and starter content plan passed. | Pass |

## Reproduce from a reviewed tag checkout

Use the locked CI dependencies, FFmpeg and Chrome with Playwright. Set ARCHIVE to the absolute verified asset path. Use a fresh output directory and a separate location for verification output so the downloaded checksum is preserved.

```sh
OUT=$(mktemp -d)
(cd "$(dirname "$ARCHIVE")" && shasum -a 256 -c offline-kit-alpha4.tar.gz.sha256)
python3 scripts/verify_alpha_rc.py "$ARCHIVE" "$OUT"
python3 scripts/check_release.py --root .
python3 -m unittest discover -s tests -p test_onboarding_storage.py -v
python3 scripts/validate_release_rollback.py --baseline fixture --report "$OUT/rollback.json"
python3 scripts/run_ci_tests.py --report "$OUT/regression.json"
python3 scripts/audit_dependencies.py --root . --online --output "$OUT/advisories.json"
tar -xzf "$ARCHIVE" -C "$OUT" 'offline-kit/manual/*'
python3 tests/ui/check_packaged_manual.py "$OUT/offline-kit/manual"
bash -n bootstrap.sh
make plan
make content-plan PROFILE=starter
```

## Before reconsideration

Correct notices in the candidate source, renew both reviews with fresh build evidence and rerun all required checks. A changed candidate needs a new digest and fresh matrix. Obtain independent privacy and licensing review. Verify clean setup, genuinely unsupported media, M1 performance, offline operation, interruption, recovery and ejection on physical devices. Keep #16 open pending review of that evidence.
