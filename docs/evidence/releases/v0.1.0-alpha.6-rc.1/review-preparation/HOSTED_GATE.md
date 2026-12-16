# Hosted gate review — 2026-12-15

Reviewed `.github/workflows/release-acceptance.yml` at release source `ac164b486af3e47fdd3c5245310e92676191d90e`. All seven required CI checks and policy tests succeeded for that commit; distribution was skipped.

The distribution job is explicit-dispatch only, requires the protected release ref and `arelis-offlink` as both actor and triggering actor, and verifies the release-read credential's login before checkout. It reads CI check runs exclusively through the built-in `GITHUB_TOKEN` with `checks: read`. The separate credential handles checkout, artifact reads and branch rules. Checkout does not persist credentials. The job validates check pagination, branch protection, archive/source evidence and the independent review ID; it does not publish a release.

Live metadata inspection confirmed `RELEASE_READ_TOKEN` exists by name and `APPROVED_RELEASE_REVIEW_ID` is absent. Secret contents were not retrieved or printed. Existence is not proof of token identity, access, expiry or suitability; those remain unvalidated by a successful hosted run.

Successful distribution verification remains blocked on complete evidence, licensing and explicit final approval. Do not invent approval, set the approval variable to a provisional hash, or dispatch a knowingly failing run as evidence of success. Once those prerequisites are met, separately authorize candidate tag/assets and hosted verification. No tag, asset, distribution dispatch or release publication occurred in this review.
