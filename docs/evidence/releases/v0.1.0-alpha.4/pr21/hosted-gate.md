# Hosted release gate review · December 15, 2026 UTC

**Distribution blocked.** Read-only inspection of GitHub Actions, effective rules, repository and organization settings, release assets and check runs. No secret values were recorded. No workflow was dispatched.

## Confirmed

- The [workflow](https://github.com/offlink-labs/offline-kit/blob/dd27d59846435992de82e0305d38b4044324bbe6/.github/workflows/release-acceptance.yml) is active on protected `release`. Its file matches the reviewed PR. All seven required checks match the policy and use GitHub Actions integration 15368. All seven and the policy tests passed on the [merge](https://github.com/offlink-labs/offline-kit/commit/dd27d59846435992de82e0305d38b4044324bbe6). The saved PR-head snapshot matched a fresh query.
- The [push run](https://github.com/offlink-labs/offline-kit/actions/runs/49445783045) skipped distribution by design. GitHub returned zero manual runs for this workflow. A successful policy job alone grants no distribution approval.
- The branch requires a PR, linear history and resolved review threads. Its required approval count is zero. Neither policy-tests nor distribution is one of the seven required contexts. The workflow cannot prevent direct publication outside the gate.

## Blocking findings and actions

1. The repository and organization settings visible to this repository listed no `RELEASE_READ_TOKEN`. Provision the designated publisher's least-privilege token for read access to releases, checks and applicable rules. Verify identity and access in a controlled run. No credentials were exercised for the missing secret.
2. No `APPROVED_RELEASE_REVIEW_ID` was listed. Leave it unset until independent approval. Restrict edit access, then bind it to the exact signed-off review including all exceptions. A zero-review PR rule cannot establish reviewer independence.
3. [Alpha.5](https://github.com/offlink-labs/offline-kit/releases/tag/v0.1.0-alpha.5) targets commit `d85587e8b6947ab889615668a526c1f66082fd75`. GitHub reports archive SHA-256 `368d661fdf22d217f8b2b664c63af211401429b9c63c0cb780b2950651c9b4e4`. This is asset metadata. No independent download was performed. The tag diverges from the reviewed branch. Its Chat adapter has the same pre-fix blob. Only the packaged manual check was returned for this commit. The protected branch has no Alpha.5 acceptance record. Do not transfer PR #21 results.
4. Select the intended candidate with the Chat fix, collect the seven checks on its exact commit, verify the archive and sidecar, and record independent privacy and licensing reviews. Refresh the PR #21 build reviews if applicable after December 24, 2026 UTC. Complete or explicitly defer eligible manual trials with risks, mitigations, owners and expirations. Failures and mandatory reviews cannot be waived.
5. Publish the reviewed evidence on the protected branch and verify its links. Obtain approval for the computed review ID before setting the variable. Dispatch the distribution job from the protected branch for that tag and record. Require a successful run for those bytes before promotion.

Consider requiring policy tests in branch protection alongside a coordinated policy update. The workflow currently requires the exact seven-context set, so a unilateral rules change would block validation. Keep the manual dispatch separate from normal PR checks.
