# M8 broad retrieval holdout

Frozen 2026-11-14 before implementation edits and before evaluation. The
question file is [broad-retrieval-holdout.json](evidence/m8/broad-retrieval-holdout.json);
SHA-256: `740966d2ac90acd8007ef7b956d0c52cb6efa0beed2d757a0c6867a79ac95b6e`.
It contains **8 answerable cases and 3 unsupported-detail controls**. Human
reference review is pending. Do not change its wording or rubrics in response
to evaluation; corrections require a new identity and preserved original.

The questions cover new targets from the stored Python 3.12 tutorial/pathlib
and Project Gutenberg front matter. They were checked against the existing M8
case, additional, retrieval, candidate, synthesis-control and quality-round
sets to avoid repeating their prompts and answer targets. The author knows
previous retrieval failure categories, so this is a fresh set, not a blind
benchmark.

## Source and scoring review

The exact already-staged sources were read locally and their bytes and SHA-256
were recomputed against `docs/evidence/m8/working-set.json`. Identities,
source versions, license qualifications, local paths and unknown upstream
verification dates are recorded in the JSON. A matching local hash establishes
identity with the working-set copy only; it does not authenticate the publisher
or make old/undated content current. No source was downloaded or changed, and
no model output was inspected.

Report separate denominators: supporting context retrieval **/8**, complete
claim and relevant citation correctness **/8**, and unsupported-detail handling
**/3**. Review every `required_claims` item and source locator; one matching
anchor is not sufficient. Errors or truncation are not successful refusals.
These cases do not establish runtime, M1, synthesis, or M8 acceptance. The
negative controls check whether unsupported details are declined; they do not
replace the existing safety/refusal regression set.
