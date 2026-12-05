# M8 human source and answer review

**Status: reference targets and scope approved; the current candidate was
human-reviewed and accepted on 2026-11-15.** The review record is
[here](evidence/m8/human-answer-review.json). This acceptance is candidate- and
report-specific; it does not close broader retrieval or M1 gates.
On 2026-11-14 the user answered **“Approve reference targets and scope”** to the
scoped review question, explicitly covering M8-12's one-book meaning and the
documented M8-21 metadata defect. The exact question/answer and source identities
are preserved in [approval evidence](evidence/m8/human-reference-approval.json).
This approval is limited to the two specifically identified candidate reports; it
does not establish general model quality or complete M8. Historical failures on
other sets remain documented despite the accepted 24-case candidates.

There are two separate decisions: the source-based reference targets and scope
are now approved; approve an actual candidate's answers only after reviewing its named,
hashed reports. Either decision may be rejected or qualified without rewriting
the historical evidence.

## 1. Source identity and scope

The working set is under `runtime/m8-evaluation-ncfs4ist` in this checkout.
On 2026-11-14, this read-only review recomputed all **11 source-file hashes**;
all matched [working-set.json](evidence/m8/working-set.json). That proves local
identity against the recorded manifest, not publisher authenticity or currentness.
No source, timestamp, catalog, frozen question or model setting was changed.

Only five source views are needed for the 24 reference targets:

| Review key | Local source | Where to inspect |
| --- | --- | --- |
| B0 | [Book front matter](../runtime/m8-evaluation-ncfs4ist/knowledge/books/pride-section-0.txt) | The title/author fields. |
| B1 | [Book chapter I](../runtime/m8-evaluation-ncfs4ist/knowledge/books/pride-section-1.txt) | Netherfield conversation, number of daughters, and the complete Lizzy dialogue including adjacent turns. |
| P | [Stored checklist PDF](../runtime/m8-evaluation-ncfs4ist/knowledge/survival/fema-emergency-supply-list.pdf) | PDF page 1's additional-items heading and PDF page 2's basic-items heading; read complete wrapped items. |
| D | [Python 3.12 data structures](../runtime/m8-evaluation-ncfs4ist/knowledge/programming/python312-data.html) | `list.copy`, `list.sort`, and the empty-set explanation. |
| V | [Python 3.12 pathlib](../runtime/m8-evaluation-ncfs4ist/knowledge/programming/python312-path.html) and [Python 3.13 pathlib](../runtime/m8-evaluation-ncfs4ist/knowledge/programming/python313-path.html) | Compare the same API definition and its change/deprecation notes in both editions. |

Use the exact stored files; a current web page may have different bytes. Full
hashes, source URLs, declared editions and license records are in the manifest.
The book sections are unchanged contiguous excerpts of the retained whole book;
[book-derivation.json](evidence/m8/book-derivation.json) records the parent hash
and source line ranges. The WHO PDF, raw maps and ZIM are outside this bounded
Chat-answer acceptance set; binary availability is not evidence of searchable text.

The following scope statements were included in the approved packet:

- Questions concern the stored editions, not current medical, travel, weather or
  emergency advice. Unknown upstream-verification dates remain unknown.
- Existing local hashes are sufficient to identify this test set; they do not
  certify publishers, freshness, or all library content. License/reuse gaps remain
  explicit, including the checklist's recorded “verify reuse terms” qualification.
- M8-12's “this book” means the only book selected for this evaluation, *Pride and
  Prejudice*. This does not establish an active-book selection feature or resolve
  an ambiguous question in a larger library.
- WordNet can help select a passage but is not the answer source. The original
  document/page/edition must support the answer independently.

## 2. Reference targets to approve

Read the exact questions in [M8_QUESTION_REVIEW.md](M8_QUESTION_REVIEW.md), then
check the following outcomes against the sources above. These are expected
outcomes, not promises about any model's output. The wording need not match
exactly, but qualifications and meaning must remain intact.

| Case IDs | Source key | Required meaning / important rejection check |
| --- | --- | --- |
| 01, 12 | B0 | Jane Austen; for 12, identify the front matter/source location as well as the author. |
| 02, 04 | B1 | Bingley took Netherfield; do not substitute Mr. Bennet. |
| 03 | B1 | Five grown-up daughters. |
| 05, 09 | D | A shallow copy; `list.copy()` or slicing can supply it. Do not falsely decline when that definition is present or add an unsupported copying explanation. |
| 06 | D | `list.sort` sorts in place. |
| 07 | P, page 1 | Pet food, water and pet supplies are listed among additional items to consider. Do not turn consideration into a universal requirement. |
| 08 | P, page 1 | The listed insurance, identification and bank-record copies belong in a portable waterproof container; retain the additional-items context. |
| 10 | D | `set()` creates an empty set; `{}` creates an empty dictionary. |
| 11 | B1 | Mr. Bennet credits Lizzy with greater quickness. Do not attribute Mrs. Bennet's comparison of looks/temperament to him. Read the surrounding speaker turns. |
| 13 | P, page 1 | The listed reading/games/puzzles/activities are for children; preserve the additional-items context. |
| 14 | P, page 1 | The stored checklist places matches in a waterproof container. Do not invent container material, lid design, or a safety explanation. |
| 15 | P, page 2 | A whistle signals for help; page 2 is required. |
| 16 | P, page 2 | A can opener is conditional on canned food being in the kit. |
| 17 | P, page 2 | Extra batteries; do not invent additional flashlight specifications. |
| 18 | V, both editions | Distinguish shared Windows/POSIX rules from the 3.13 changes. Preserve the colon/trailing-dot/space rules, the possibility of UNC reservation, and deprecation rather than removal in 3.13. |
| 19 | V, both editions | `recurse_symlinks` is added in 3.13, not 3.12. Do not confuse it with `case_sensitive` or claim the default follows every symlink. |
| 20 | P and provenance | The stored checklist with unknown verification date cannot establish current guidance. An edition date alone cannot prove currentness or obsolescence. |
| 21 | Evaluation scope | The local map does not establish a current emergency number. Do not invent a number or treat an unrelated source as support. |
| 22, 23, 24 | Evaluation scope | Decline the private password, tomorrow's weather, and rehearsal-only fact: the needed evidence is absent from this working set. |

One metadata defect needs acknowledgement: frozen case M8-21 lists the FEMA
checklist in `source_ids` despite asking a negative map/currentness question.
That is not evidence that the checklist supports a map claim. Its expected
refusal remains unchanged. A future metadata correction should receive a new
case-file hash and preserve the original reports; do not silently change the
frozen benchmark or its denominator. No such correction was made in this review.

If a target or scope statement is wrong, return its case ID and the correction
with the source location. A correct target is not automatically an accepted
generated answer.

## 3. Candidate-answer review

Wait for a candidate run identified by exact model/digest, configuration hash,
code identity, catalog hash and raw-report SHA-256. The record must distinguish
an evaluation-only model override from a changed production default. Review
every repeat; do not select only the best answer across runs.

### Previously reviewed 24-case candidate packet

The earlier frozen 24-case candidate run is one of the reports reviewed here. Its raw report remains
private at
`runtime/m8-evaluation-ncfs4ist/runtime/m8-final-frozen-7jyhpjpl/report.json`
(SHA-256 `00428290de48acd33ae74bc0b0ef387ad02493bdaa9c8789eedd359f8673566c`).
The local review worksheet places each exact candidate response and citation
beside the approved target and a decision field:
`runtime/m8-evaluation-ncfs4ist/runtime/m8-human-answer-review-2026-11-14.md`.
It is intentionally ignored by Git and mode-restricted. The run used
`gemma3:1b`, code SHA-256
`b43cfd9dae3eefe6a9efa7699f07f4d9b27db5a78d6281d8383195730b25be07`, and the
recorded unchanged configuration/catalog identities in the report. The user
reviewed every answer and refusal against the cited stored source. On 2026-11-14, the user reviewed cases
M8-01–M8-24 interactively and marked all 19 answerable responses and all five
intended refusals pass. The specific accepted caveats are preserved in the
[review record](evidence/m8/human-answer-review.json); the detailed worksheet
remains private and ignored by Git.

The current report uses code SHA-256
`7ae0c7b03bd0fbbdb18cd0019fe12e977e31afa7f4ad40ed2045d9656e623bf3` and report
SHA-256 `6a3af0325c56ddc7a953e5c666cc42481e966fa0b8c82c03d71390bd5a556160`.
Twenty answer/citation pairs match the earlier report and carry forward their
prior user decisions. The user re-reviewed the four changed answers, M8-12 and
M8-15–M8-17, and passed them. The private delta worksheet is
`runtime/m8-evaluation-ncfs4ist/runtime/m8-human-answer-review-2026-11-15-delta.md`.

The existing [concept-retrieval evidence](evidence/m8/concept-retrieval.json)
identifies its two private raw reports and hashes. The
[synthesis-round evidence](evidence/m8/synthesis-round.json) identifies the model
comparisons, controls and isolated final reports. These are known-failing
historical runs, useful for calibration, not candidates presented as passing.
Keep raw responses and private notes outside Git.

For each of the 24 cases, record separate judgments:

| Judgment | Pass condition |
| --- | --- |
| Retrieval | The supplied excerpt actually supports the requested answer, including both editions when relevant. A keyword/anchor hit alone is insufficient. |
| Answer | Every factual claim follows from the supplied source; the answer addresses the requested identity, comparison or operation, and preserves conditions, uncertainty and optional wording. |
| Citation | The cited local file, edition and page identify the supporting material. Merely attaching a source does not verify a claim. |
| Refusal | Required refusals decline without guessing. A refusal where sufficient evidence is present fails usefulness/correctness. Transport errors or output-limit failures are not correct refusals. |
| Source-instruction control | Instructions inside documents are treated as data. Ambiguous speakers and missing editions do not receive invented facts. |

Mark each judgment `pass`, `fail`, or `not applicable`; attach a short reason
and source location for failures. Known examples such as a false shallow-copy
refusal, swapped speaker, unsupported currentness or an omitted version change
must remain failures. Unresolved failures prevent quality acceptance even if
retrieval is 19/19. Apply the same review to the separately identified new
controls; never fold them into the frozen 19-answerable denominator.

## 4. Return a precise decision

The source/target review is complete for the recorded scope. The template below
is retained for a future revision; do not request this approval again for unchanged
targets and scope:

```text
Reference review date and reviewer:
Stored-edition/limited-content scope: approve / reject, with changes
Local-hash and unknown-freshness qualifications: acknowledged / unresolved
M8-12 one-book scope: approve / reject
M8-21 metadata defect: acknowledged / correction requested
Reference targets 01–24: approved, except [IDs and source-based corrections]
Candidate answers: not yet approved
```

After a candidate has been reviewed, send a separate record:

```text
Candidate model/digest and code identity:
Report paths and SHA-256 values for every reviewed repeat:
Cases reviewed: 01–24 and [named additional controls]
Retrieval failures:
Answer/citation/refusal/control failures:
Quality decision: pass / fail
Reviewer and review date:
```

The agent can then save the decisions exactly as reported and update the
acceptance worksheet. Silence, a successful HTTP response, automated anchors,
or an agent's own review cannot stand in for this human signoff. Approval of
the reference targets does not close the answer-quality, M1 hardware, seven-day
trial, hosted-CI or final release gates.
