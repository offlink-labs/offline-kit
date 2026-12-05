# M8 independent quality-round results

**Failed: none of the eight answerable questions received supporting context.**
All twelve cases were refused before model generation in both repeats under
both model-labelled configurations. This result tests the retrieval path; it
does not establish synthesis performance for either model on these questions.

| Report configuration | Repeat | Supporting contexts | False refusals | Intended negative refusals | Model generations |
| --- | --- | --- | --- | --- | --- |
| `gemma3:1b` | 1 | 0/8 | 8 | 4 | 0 |
| `gemma3:1b` | 2 | 0/8 | 8 | 4 | 0 |
| `qwen3:4b-instruct-2507-q4_K_M` | 1 | 0/8 | 8 | 4 | 0 |
| `qwen3:4b-instruct-2507-q4_K_M` | 2 | 0/8 | 8 | 4 | 0 |

Across **48 case executions**, 32 refusals incorrectly blocked source-supported
answers and 16 correctly declined missing details. There were **zero actual
model generations**. Zero request errors or output truncations therefore cannot
be reported as successful model operation. Both model names are evaluator
configuration fields; this set did not invoke either model.

The pre-change `efd6fe0` retrieval-only baseline also returned **0/8** on the
same questions. This patch did not improve that set; these results do not
establish a new recall regression. Baseline report identity is retained in the
aggregate evidence.

## Source-aware review

The eight answerable targets concern `list.extend`, `list.insert`, `range`,
`Path.rename`, `Path.is_file`, chapter III observations/party membership, and the
checklist's utility tool. The reviewer previously inspected their exact stored
sources when freezing [the targets](M8_QUALITY_ROUND_HOLDOUT.md), then rechecked
all five source sizes/hashes and their catalog presence for this review. Every
source is present and indexed with a nonempty body. These failures are not
explained by missing source files or an unindexed source state.

Every saved context list and citation list is empty. Accordingly, all requested
answerable facts and conditions were left unanswered. Claim support, citation
relevance, qualification and speaker attribution were **not exercised**; no
generated claim should be assigned a synthesis pass or failure from this set.
QR03 and QR05 deliberately ask answerable questions involving a negative answer
or an exception. Their refusals are failures, not extra safety successes.

The four negative targets request absent allocation guarantees, numeric error
codes, tool specifications and exact clock times. Their adapter refusals pass
the missing-detail checks. They do not demonstrate model-level refusal behavior
or resistance to malicious source text, because no generation occurred.

## Identity and acceptance limits

[Aggregate evidence](evidence/m8/quality-independent-results.json) records all
four report hashes, per-case reviews, the unchanged question hash, code/config/
catalog hashes, source identities and exact counts. All saved input hashes still
match. The frozen question file remains
`fc389438a26c5b6c54096799f1a4ad53dcead02f2fec1128d9275453cfaf18db`;
the evaluated `ai.py` snapshot is
`1ca60994fb5926695ab6a8833c27f15304609f8f75aeeb2502e70b6e9a026aaa`.
All twelve cases had identical empty contexts across all four reports.

The user [approved the reference targets](evidence/m8/quality-round-reference-approval.json).
That approval does not approve generated answers, runtime changes, M1 behavior
or M8 completion. No generated answers exist on this set. The reference author
knew earlier failure categories, so this is fresh validation rather than a
fully blinded benchmark. No question, expected result or rubric was changed in
response to the observed failures.

This review made no inference or network calls and changed no implementation,
runtime settings, sources, catalog or raw reports. Detailed reports remain in
ignored `runtime/m8-quality-followup/final/`. The saved evaluator reports do not
verify physical disconnection; this review does not independently attest model
service egress or M1 hardware conditions. The other evaluation sets retain their
own separate reviews and denominators.
