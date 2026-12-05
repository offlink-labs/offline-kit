# M8 synthesis investigation — 2026-11-14

**Result: useful defects fixed; answer quality still fails.** The user chose to
retain synthesized Chat answers. Model, sampling defaults, context/output limits,
idle behavior and retention remain unchanged. This is development-M5 evidence,
not M1 acceptance. [Aggregate evidence](evidence/m8/investigation.json) records
private raw-report hashes, per-case completion metadata and code identity.
The subsequent [passage relevance follow-up](M8_RELEVANCE_FOLLOWUP.md) resolves
the empty-set cutoff; the results below preserve the earlier investigation.

## Reproduction and diagnosis

The frozen 24 cases and original source files were preserved. Evaluation used
the isolated working set and existing gemma3:1b model, with OS networking limited
to localhost. No physical disconnection is claimed. Only the isolated catalog
was reindexed; its previous copy remains in the ignored investigation directory.

Three experiments distinguished extraction problems from model behavior:

| Experiment | Requests | Observation / decision |
| --- | ---: | --- |
| Original passages, baseline versus concise synthesis instructions; two repeats of five cases | 20 | Shorter-answer instructions did not reliably prevent unsupported claims or incorrect attribution. Not adopted as a fix. |
| Structured passages, same two prompt variants and repetitions | 20 | Much smaller, more relevant context, but false refusals and incorrect synthesis persisted. Adopt extraction fixes, not an accuracy claim. |
| Same model checking five correct and five deliberately wrong answers, three repeats | 30 | Returned PASS (case-insensitive) for 14/15 wrong answers and 15/15 correct controls. Rejected as a safeguard. |

For the unchanged baseline prompt, input tokens fell from 1,891 to 138 on the
shallow-copy case and from 1,748 to 380 on the reserved-path comparison. The
checklist pet case fell from 306 to 131. These are prompt-size observations,
not M1 memory measurements or proof of factual correctness.

HTML extraction previously flattened paragraph/API boundaries and could remove
literal comparison operators after decoding entities. PDF list extraction mixed
adjacent items. Source/citation budgeting also allowed the separators between
passages to truncate the final passage. These are demonstrated software defects.
The model still declined a shallow-copy question even when its entire evidence
was the correct method heading and two-sentence explanation. Cleaner extraction
therefore does not explain or resolve all failures.

## Implemented fixes

- Preserve readable HTML blocks and literal operators; omit script/style/nav
  content. Reextract cached html-v1 rows once as html-v2 during indexing. Renamed
  rows also refresh their body and FTS representation. Original files are untouched.
- Prefer complete paragraphs, API definitions and wrapped PDF list items within
  the existing character budget. Preserve prose dialogue and CRLF boundaries.
- Share exact passage selection between inference and evaluation; reserve citation
  headings and separators before selection instead of slicing the joined context.
- Reject incomplete model output before returning or saving an answer. The UI
  gives a specific safe message asking for a narrower question. Output limits
  are unchanged; this exposes a failure rather than curing it.
- Record completion reason and token counts in private evaluation reports.
  Ollama documents these response fields in its
  [generate API](https://docs.ollama.com/api/generate). Completion and citation
  presence are not factual-accuracy checks.

## Final repeat evaluation

Two complete runs of the same 24 cases each produced **15/19 supporting-context
checks**, below the required 18/19. Each run produced 14 completed model responses,
one rejected incomplete generation and nine retrieval refusals. All five intended
refusals were preserved. The four answerable retrieval misses remain unchanged.

Assistant review found the following repeated failures; human signoff is pending:

| Case | Remaining problem |
| --- | --- |
| M8-09 | Says the source lacks shallow-copy information despite explicit support. |
| M8-10 | Reaches the 256-token limit. A relevant tutorial passage is mixed with unrelated pathlib passages containing the same words. Partial answer is rejected. |
| M8-11 | Attributes Mrs. Bennet's statement to Mr. Bennet. |
| M8-18 | Gives common platform behavior but omits the requested version changes. |

Pet-supply answers now stay with the relevant checklist item in these repeats;
the glob comparison identifies the parameter's addition in 3.13. Neither result
establishes reliability beyond these observations. API-section selection and
keyword co-occurrence remain heuristics, not proof that a passage answers a question.

## Validation and remaining work

See [local validation](evidence/m8/local-validation.json) for final regression
counts, code hashes and required checks. Fixtures cover HTML migration/rename,
operators and block extraction, passage boundaries, budget separators, incomplete
generation rejection and the safe UI message. No prompt-only variant or
same-model verifier was added. Private experiment sources and raw answers are
ignored by Git; the repository remains private and these changes are uncommitted.

The next investigation should address passage relevance and attribution using
held-out questions before another frozen-case comparison. Retrieval must improve
without dropping negations or unknown constraints. Synthesis must then pass
claim-by-claim review; the existing model has not demonstrated that reliability
under unchanged settings. A model change or runtime tuning requires a separate
decision. Human source review, hosted CI, and seven actual M1 trial days remain
open. Do not start the acceptance trial by treating these failures as passed.
