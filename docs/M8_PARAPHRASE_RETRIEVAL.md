# M8 paraphrase retrieval — 2026-11-14

**The frozen retrieval threshold is met: 18/19 in two final runs. Answer quality
still fails.** This completes the authorized word-matching, passage-ranking,
additional-case testing and frozen-evaluation slice. Model and runtime settings
remain identical to private v1.3.0. These are development-M5 results; human source
review, hosted CI and M1 acceptance remain pending.

## Changes and scope

The adapter now recognizes bounded identity, metadata and storage question forms.
It expands common plural forms and two irregular verb families without adding
synonym guesses or arbitrary prefix matching. Remaining subject qualifiers,
negations and unknown terms must still match. Metadata lookups require a labeled
field; storage questions require a local subject/location statement. These are
limited English heuristics, not a semantic entailment check. Ambiguous references
such as “this book” do not establish a uniquely selected book in a larger library.

SQLite FTS supplies at most 32 candidate files. The adapter rejects candidates
without a qualifying passage and ranks the survivors by compactness of matching
terms before applying the existing source-count/context limits. HTML paragraph,
page, freshness and edition constraints remain enforced. This changes retrieval
work within a bounded pool; no M1 performance claim is made for the added work.

The author-field excerpt now contains the field value, excluding narrative
mentions and trailing license text. A prose boundary fix preserves the final
paragraph when the complete passage fits. Original sources and both production
and evaluation catalogs were not modified in this slice.

Ten synthetic regression tests cover generalized forms using invented content,
unknown/negative qualifiers, metadata versus narrative mentions, storage versus
inventory mentions, and passage ranking. Four initially failed before the first
implementation; the final suite passes. An existing refusal test now checks that
cross-page co-occurrence is rejected at the earlier candidate-ranking stage.
Its unsupported question still never reaches the model.

## Frozen evaluation

The 24 questions and source catalog retain their prior hashes. Each final run
retrieved support for 18 of 19 answerable questions (94.74%) and preserved all
five expected refusals. Each produced 18 completed model responses and six
retrieval refusals, with no service error or incomplete generation.

| Previous miss | Final retrieval result |
| --- | --- |
| M8-04: identity of the young man taking Netherfield | Supporting passage retrieved; model identifies Bingley in both runs. |
| M8-12: author-name lookup | Labeled author field retrieved; model identifies Jane Austen in both runs. It does not explicitly explain the front-matter location. |
| M8-14: matches storage | Relevant checklist line retrieved; both answers state the stored edition's container instruction. |
| M8-13: children's entertainment | Still refused; the semantic paraphrase is not resolved. |

Claim-by-claim assistant review still found false refusals (M8-05 in one run,
M8-09 in both), incorrect speaker attribution (M8-11 in one), and missing edition
differences (M8-18 in both). A completed response with citations is not a pass.
Synthesized answers remain enabled; model settings were not tuned for this score.

## Additional questions and limits

[Twelve additional questions](evidence/m8/retrieval-holdout.json) were frozen
before this implementation and not used to tune on their outcomes. They are
not an independent blind benchmark: the engineer had already inspected these
source documents. They do not change the 19-question acceptance denominator.

The final additional run passed **7/8 supporting-anchor checks** and refused
all **4 unsupported cases**. The unseen “cannot find” paraphrase missed retrieval.
Assistant review found supported answers in four of the seven completed responses;
two falsely declined despite support, and one exposed an incomplete wrapped PDF
item with misleading generated wording. The PDF anchor match therefore cannot
establish complete passage support. These failures are retained for follow-up,
not relabeled as successes or hidden in the frozen score.

## Validation and next work

The full OS-network-denied suite passed **342 tests**, zero failures/errors/skips,
in 35.621 seconds. Shell syntax, required read-only plans, release/license guard
and diff whitespace checks passed. Evaluation clients were restricted to localhost;
physical network disconnection is not asserted. No downloads, production reindex,
runtime tuning, commits, pushes or publication were performed. The evaluation-owned
Ollama server was stopped after testing.

[Aggregate evidence](evidence/m8/paraphrase-retrieval.json) binds code, questions,
catalog, runtime configuration and private raw reports by hash. Full sources and
answers remain ignored local files. [Local validation](evidence/m8/local-validation.json)
records the final checks.

M8 remains open for synthesis correctness, the newly exposed PDF continuation
gap, human source review, hosted CI and seven actual M1 days. The next quality
slice should address those failures with new controls while preserving this
frozen baseline. The retrieval threshold is met for this bounded set; it is not
a claim that arbitrary paraphrases or larger libraries are solved.
