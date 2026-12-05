# Source-grounded synthesis diagnostic — 2026-11-14

This assistant-authored set was frozen before the synthesis changes described
in [the follow-up results](M8_SOURCE_GROUNDED_RESULTS.md). It probes new
wordings and a second Python API comparison using the already selected local
library. Source passages were read before generation; human review of these
targets and any generated answers is pending. This is diagnostic evidence, not
a blind acceptance set.

| ID | Question | Expected source-based outcome | Source |
| --- | --- | --- | --- |
| M8-SG01 | What does `list.copy()` return? | It produces a shallow copy; the Python reference also gives slicing as an equivalent. | `python312-data` |
| M8-SG02 | What does Mr. Bennet say about Lizzy and her sisters? | He says she has something more of quickness than her sisters. | `book-section-1` |
| M8-SG03 | How does `PurePath.is_reserved` differ between Python 3.12 and Python 3.13 in terms of Windows names? | 3.13 adds the listed Windows name rules and deprecates the method; do not attribute those changes to 3.12. | `python312-path`, `python313-path` |
| M8-SG04 | How did `Path.glob` differ between Python 3.12 and 3.13 for `recurse_symlinks`? | Python 3.13 added it; it is absent from the 3.12 signature/change notes. | `python312-path`, `python313-path` |

The exact questions, expected passages, source IDs, and holdout digest are in
[machine-readable evidence](evidence/m8/source-grounded-diagnostic.json).
