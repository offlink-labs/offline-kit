# Software release acceptance

Use a separate record for every kit archive. [Alpha.4 review](evidence/releases/v0.1.0-alpha.4/README.md) is the first blocked example. This implements the software gate for [#17](https://github.com/offlink-labs/offline-kit/issues/17). Keep [#16](https://github.com/offlink-labs/offline-kit/issues/16) open until the tested release has an explicit distribution decision.

## Qualification scope

The software target is Apple Silicon on macOS 14 or later, using writable external APFS with working ownership, private permissions and links. Initial setup requires internet. The qualification sample below does not establish every intervening OS, chip, memory or storage combination. Report all gaps. Change [policy](../config/release-acceptance.json) before collecting results for additional targets. Treat native installers and standalone content packages as unqualified until they have format-specific verification. This verifier accepts only named kit tar.gz archives with corresponding source and release notes.

| ID | Mac | macOS | External storage | Setup |
|---|---|---|---|---|
| A | M1 8 GB | 14.x | APFS SSD | Clean |
| B | M1 8 GB | 14.x | APFS USB flash | Clean |
| C | M5 24 GB | 26.x | Encrypted APFS SSD | Existing Ollama |
| D | M5 24 GB | 26.x | APFS USB flash | Existing Ollama |

Use a clean supported host for A and B. A new folder alone cannot establish a clean install. Use separate disposable media and synthetic data. Never erase a working kit or unplug active storage to simulate a fault. For each row follow [first run](onboarding/FIRST_RUN_CHECKLIST.md) and the exact expected results in the generated record. Record OS point version, machine configuration, browser, runtime, storage, encryption, free space and date. Include measured model timings and observed memory pressure. Keep credentials, serials, private files, chat history and personal identifiers out of evidence.

## Collect and review

Run from the repository root with Python 3.12 or 3.13, Bash and Git. Use a trusted checkout with the candidate commit available locally and the same pinned map overview. The separate Makefile preserves the main Makefile hash covered by the build review. Example for a fresh review of the published Alpha.4 archive and adjacent checksum in the current directory, using the recorded check snapshot for replay only.

```sh
export TAG=v0.1.0-alpha.4
export BUILD_SHA=9e4ee54df77c12d867cca53679ab39e86aeee227
export ARCHIVE="$PWD/offline-kit-alpha4.tar.gz"
export CHECK_RUNS="docs/evidence/releases/$TAG/check-runs.json"
export RECORD="$(mktemp -d)/acceptance.json"
make -f Makefile.acceptance release-acceptance
make -f Makefile.acceptance release-acceptance-report
make -f Makefile.acceptance release-acceptance-verify
```

Collection creates a new JSON record exclusively. A fresh record always rejects. For a new release use its actual values, compare the tag commit and published digest independently, and supply fresh GitHub check-runs JSON for that commit. Omitting CHECK_RUNS leaves all contexts missing. The collector checks the sidecar, safe archive inventory, notices, privacy patterns, pinned assets and tracked source bytes. It never installs the archive. Untracked generated output still requires review. A matching source subset cannot establish how generated assets were built.

The version 1 schema follows the [generated record](evidence/releases/v0.1.0-alpha.4/acceptance.json). Keep build, expected, environment targets and CI fields intact. Complete the following fields.

1. In each environment record `os_version`, `machine`, `browser` and `runtime`. Put storage observations in machine or the linked test log. Record the actual sign-in path and any enabled login method.
2. For each check record `pass`, `fail` or `deferred`, a specific observed result and an HTTPS evidence link. The reviewer must open links and confirm they support this digest. The validator checks link form only.
3. Each manual deferral needs `risk`, `mitigation`, `owner` (role) and a future ISO date in `expires`. Link the deferral rationale. Failure, missing CI, expired build reviews, privacy and license review cannot be waived. Hardware exceptions keep the underlying physical tests open.
4. Keep `decision` at `reject` while blocked. For a proposed acceptance set it to `accept` or, with deferrals, `accept-with-limitations`. Run the report target. The review ID hashes every field except approval, including the artifact digest, source, results, policy and decision.
5. Obtain explicit approval referencing the review ID and every exception. Set `approval` to an object containing `role`, `date` (YYYY-MM-DD), `url` (HTTPS decision record), `review_id` and `exceptions` (sorted deferred check IDs, otherwise an empty array). Run verify again. Any changed evidence requires fresh approval. Preserve the reviewed JSON under `docs/evidence/releases/<tag>/acceptance.json`. For multiple assets use separate records and dispatch each separately using the workflow record filename input.

## Hosted enforcement

[Workflow](../.github/workflows/release-acceptance.yml) runs policy tests on PRs and release pushes. The distribution job is an explicit dispatch from the protected release branch for an existing candidate tag. Only `arelis-offlink` may dispatch or rerun distribution. The job verifies that `RELEASE_READ_TOKEN` belongs to that account before checkout. Use a fine-grained token scoped to this repository with read-only Contents and Metadata for checkout, release downloads and branch rules. Checkout does not persist credentials.

The distribution job grants its built-in `GITHUB_TOKEN` only `checks: read`. A separate step uses it to list check runs for the resolved tag commit. Neither token has publishing duties. The PR policy test job keeps its own read-only checkout and requires no release secret.

Restrict changes to the repository variable APPROVED_RELEASE_REVIEW_ID to authorized reviewers. After reviewing evidence, set it independently to the approved hash. Never place the token in an evidence file.

The job resolves the actual tag, downloads the exact asset and sidecar, checks live protection requirements and GitHub Actions results, reruns verification, and compares the independent approval. Missing settings, changed rules or truncated check responses block the job. Local JSON alone cannot authorize hosted distribution. Require a successful distribution run for these bytes before promotion. The job does not publish, revoke assets or change repository rules. Direct GitHub release creation remains possible outside this workflow.

Run `python3 -m unittest discover -s tests -p test_release_acceptance.py -v` to exercise approval, integrity and failure paths.
