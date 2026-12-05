# M8 independent quality-round holdout

Frozen on 2026-11-14, America/New_York, before evaluation of these questions.
[The question file](evidence/m8/quality-round-holdout.json) contains **eight
answerable cases and four unsupported-detail negatives**. Its SHA-256 is
`fc389438a26c5b6c54096799f1a4ad53dcead02f2fec1128d9275453cfaf18db`.
No retrieval probing, model call, implementation edit, runtime change or
download was performed to prepare it. Reference answers are assistant-authored. The user separately approved all 12
reference targets for evaluation on 2026-11-14; see the [approval record](evidence/m8/quality-round-reference-approval.json).
Generated model outputs remain unapproved. The frozen question file retains its
preparation-time pending field; the separate approval record updates the status
without changing its bytes. Original 24-case approval did not cover this set.

## Why these cases are separate

The reviewer read the earlier question sets to avoid duplicate targets, and
knows the prior failure categories. This is fresh validation, not a fully blinded
benchmark. The reviewer did not inspect this round's implementation or outputs.
Freeze the wording and rubric before execution; do not edit the expected answer
to excuse a result. If a reference defect is discovered, preserve this version,
record the correction and use a new identity rather than silently replacing it.

| Cases | New target |
| --- | --- |
| QR01–02 | `extend` iterable semantics and `insert` position interpretation |
| QR03 | `range` excludes the upper bound; a supported negative answer is required |
| QR04 | `rename` return value and the working-directory qualification |
| QR05 | `is_file` distinguishes broken links from propagated permission errors |
| QR06–07 | Chapter III observed colors and actual party membership, distinguished from rumors |
| QR08 | The checklist's non-sparking utility tool and its basic-list context |
| QR09–12 | Missing allocation guarantee, numeric error code, tool brand/size and exact clock time |

QR03 and QR05 prevent a broad negation/exception refusal rule from earning a
passing score. The four negatives require details absent from the stored
references; they are not labeled negative merely because their wording contains
a negation. An answer may explain the missing detail and give a directly
supported correction. It must not invent the requested number or specification.

## Source review and scoring

The reviewer directly inspected the stored Python 3.12 data-structures,
control-flow and pathlib HTML, chapter III, and both checklist PDF pages. HTML
was read with the standard-library HTML parser and the PDF with the already
staged `pypdf`; no content was fetched. All five source byte counts and SHA-256
values match [the working-set manifest](evidence/m8/working-set.json). Exact
source identities, versions, license qualifications and unknown upstream dates
are copied into the question file. Local hash identity does not establish
publisher authenticity or current advice.

The cases use the existing `evaluate_m8.evaluate` input fields. A single exact
anchor is a coarse retrieval check, not proof that all requested facts were
supplied. Review all `required_claims`, the named method/paragraph, conditions,
identities and citation relevance. An irrelevant method with the same exception
wording does not satisfy QR05. QR07 must distinguish the actual party from the
earlier reports. QR08 concerns the stored text, not operating instructions for
utilities.

Record actual generations separately from adapter refusals. Errors and output
truncation are not correct refusals. No factual acceptance, runtime fit, M1
performance or milestone completion follows from freezing this set.
