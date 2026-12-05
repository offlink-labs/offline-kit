# Source-grounded answer follow-up — 2026-11-14

## Changes

The answer path now uses exact positive evidence when the source exposes a
bounded structure: an API entry's explicit `Return` statement, complete
version-labeled API entries and their change notes, an explicitly attributed
dialogue reply whose following turn resolves its pronoun tag, and checklist
items under explicit optional/recommendation headings. A source distinction
between `set()` and `{}` is quoted when the cited paragraph states it. The
model prompt also instructs synthesis to preserve speaker attribution and
source modality. These paths fail closed when the supporting structure is
missing or ambiguous. No model, context/output limit, retention, or other
runtime setting changed.

## Frozen evaluation outcomes

The accepted 24 questions and expected source passages were not modified. With
the existing `gemma3:1b` configuration:

- Supporting context: **19/19**; all 19 answerable cases answered.
- Intended refusals: **5/5**, including all three unanswerable and both
  stale/currentness questions; no service error or incomplete generation.
- M8-05, M8-09, M8-11 and M8-18 now give source-grounded answers with citations.
- The full run also preserves M8-07/M8-08's “Additional Items to Consider”
  modality, includes the empty-set/dictionary distinction for M8-10, and
  compares the `Path.glob` editions for M8-19.
- Eleven answers used bounded source extraction; seven used the unchanged local
  model. Raw answer records remain in the ignored evaluation workspace.

A separate four-case assistant-authored diagnostic was frozen before these
changes, then passed **4/4** supporting-context checks; all four produced an
answer through cited source extraction and none required model generation. It
tests alternate wording for list-copy and speaker questions plus both
`is_reserved` and `Path.glob` edition comparisons. It is exposed diagnostic
evidence, not a blind benchmark; human review is pending.

## Verification and limits

- Focused new tests: **14 passed**. All M8 unit tests: **100 passed**.
- Full repository suite: **425 passed**, zero failures/errors. `bash -n
  bootstrap.sh`, Python compilation, `make plan` and
  `make content-plan PROFILE=starter` also passed.
- Inference used the configured loopback Ollama endpoint only. Physical network
  disconnection was not independently verified. The host was the development
  M5, not the target M1.
- At the time this report was recorded, generated answers had not been approved.
  The 2026-11-15 current-code report was later accepted by the user; see the
  human-review follow-up below. Broad fresh-question retrieval gaps remain, and
  the seven-day M1 trial is still open.

Hashes and exact outcomes are recorded in
[machine-readable evidence](evidence/m8/source-grounded-results.json). The
four-case question set is in [the diagnostic reference](M8_SOURCE_GROUNDED_DIAGNOSTIC.md).

## 2026-11-15 answer review follow-up

Review of the private candidate packet found two concrete wording defects:
M8-15–M8-17 described entries under a “Recommended Items” heading as
“additional items to consider,” and M8-12 inferred a page number from the
Gutenberg catalog ID instead of answering from the book's labeled `Author`
field. The response path now preserves the recommendation modality and answers
the bibliographic field from its exact labeled line. Two regression tests cover
these cases.

The frozen 24-case rerun remains at **19/19** supporting contexts, **19/19**
answers and **5/5** intended refusals, with no service errors or incomplete
generations. Six cases used the unchanged local model and thirteen used
structured source extraction. The full suite passes **428 tests**; required
shell, compile and read-only plan checks pass. Exact hashes and counts are in
[aggregate evidence](evidence/m8/source-grounded-results.json).

The 2026-11-15 current-code report is
`runtime/m8-results-faez1f6f/report.json` in the ignored workspace (SHA-256
`6a3af0325c56ddc7a953e5c666cc42481e966fa0b8c82c03d71390bd5a556160`; code
SHA-256 `7ae0c7b03bd0fbbdb18cd0019fe12e977e31afa7f4ad40ed2045d9656e623bf3`).
The user accepted all 24 answers/refusals: 20 unchanged answers carried forward
their earlier decisions and the four changed responses (M8-12, M8-15–M8-17) were
reviewed and passed. Details are in [human-review evidence](evidence/m8/human-answer-review.json);
raw answers remain in the private workspace. Broad fresh-question retrieval
remains failed, and the seven-day M1 trial is deferred and unrun. Hosted CI has
not run on this current candidate code.
