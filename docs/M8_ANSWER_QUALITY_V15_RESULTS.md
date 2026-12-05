# M8 answer-quality v15 results

The user accepted the exact 12-case holdout at SHA-256
`086816c7e9999fe87f171dd3f87491b0199e0947984981890f5abebcf2c2e9ef`. A
catalog artifact created one second before acceptance was excluded. The accepted
catalog was built afterward and used for both authorized inference repeats. See
the [acceptance record](evidence/m8/answer-quality-v15-user-acceptance.json),
[frozen holdout](M8_ANSWER_QUALITY_V15_HOLDOUT.md), and
[machine-readable results](evidence/m8/answer-quality-v15-results.json).

| Lane | Correct and supported positives, repeat 1 | Repeat 2 | Clear numeric-control declines |
| --- | ---: | ---: | ---: |
| Strict FTS | 1/8 | 1/8 | Retrieval refusal on 4/4 each |
| IDF-weighted RRF | 8/8 | 8/8 | 3/4; 4/4 |
| IDF-weighted RRF with paired validation | 8/8 | 8/8 | 3/4; 4/4 |

**Decision: candidate failed the control gate.** Weighted RRF cleared the 7/8
positive threshold in both repeats and improved positive answering over strict
FTS. In repeat 1 it answered the unsupported land-percentage question with the
source's more-than-90-percent ocean-warming figure and did not explicitly
refuse. In repeat 2 it stated that the source did not provide a percentage for
land. That yields 3/4 and 4/4 clear control declines; the predeclared gate
requires 4/4 in both repeats. The other three numeric controls were refused in
both repeats.

Paired validation rejected no answers and did not catch the land-versus-ocean
subject mismatch. The sentence selector and numeric checks therefore do not
ensure that a number belongs to the subject asked about. See the
[case-by-case review](evidence/m8/answer-quality-v15-answer-review.json).

A separate zero-generation preflight report and two later inference reports
appeared in another ignored runtime workspace. They are excluded from the
accepted two-repeat result because the authorization covered exactly two
inference runs; their hashes and disposition are recorded in the results JSON.
The accepted pair generated ten answers per repeat using local `gemma3:1b` through Ollama 0.40.16. The
service was cloud-disabled, bound only to `127.0.0.1:11436`, and stopped after
the repeats. The existing service on port 11434 was left untouched. Physical
offline status was not verified. No production retrieval, prompt, model,
configuration, or runtime settings changed. Raw reports remain private under
ignored runtime storage; the accepted reports and additional artifacts have
separate hashes and dispositions in the results JSON.

The candidate remains evaluation-only. This holdout is exposed and must not be
reused for tuning. A future candidate must explicitly decline an unsupported
requested subject even when selected evidence contains a related quantity for
a different subject. The separate seven-day target-M1 trial remains pending.

## Additional reports outside the authorized pair

Three more report artifacts appeared in a separate ignored runtime workspace
after the two authorized inference reports: two contain generations and one
contains zero generations. They use a second catalog hash. The acceptance
authorized exactly two inference repeats, so these later artifacts are excluded
from the v15 score and are preserved only as private audit records in the
[machine-readable results](evidence/m8/answer-quality-v15-results.json). Their
presence further exposes the holdout; no additional run or tuning is authorized
by the v15 acceptance.
