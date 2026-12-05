# M8 concept retrieval — 2026-11-14

**19/19 supporting-context checks passed in both final runs. All five intended
refusals were preserved.** The frozen cases, source catalog, gemma3:1b model and
runtime configuration are unchanged. This is development-M5 evidence, not M1
performance or final answer-quality acceptance.

## General matching, not a case-specific answer

The approved WordNet experiment supplies independently authored lexical
relationships. No question ID, checklist answer, or entertainment-specific rule
was added to application code. The dictionary's exact bytes are pinned by hash.

Literal retrieval runs first. Only when it finds no qualifying passage does the
adapter try expanding one term using noun synonyms or a narrowly related noun
whose definition explicitly uses a synonym and shares an immediate parent.
Broad parent classes are excluded; the algorithm does not accept every related
word or traverse arbitrary ancestors. Query, sense, alternative and candidate
counts are bounded. All remaining terms must still match literally, including
ordinary inflections, within the same paragraph or PDF item. Negated, exclusion,
currentness, numeric and API-identifier queries do not use this fallback.

For the former miss, the dictionary links entertainment/amusement with one sense
of game through an explicit definition and shared recreation parent. The subject
children remains a literal constraint. Retrieval now returns the complete
checklist item, with its page-1 citation, and both final responses are supported
by that item. WordNet helps select evidence; the checklist remains the cited
answer source. Lexical relationships are relevance heuristics, not entailment
proof: word-sense ambiguity and larger-library behavior remain limitations.

## Validation

| Check | Result |
| --- | --- |
| Frozen answerable questions | 19/19 in each of two final runs |
| Frozen intended refusals | 5/5 in each run |
| Completed responses / retrieval refusals | 19 / 5 per run; no service errors or incomplete generations |
| New predeclared controls | 12/12: four unrelated positive paraphrases and eight negative controls |
| Earlier additional question set | 7/8 supporting checks; all four unsupported cases still lack context |
| Full regression suite | 364 passed; no failures, errors or skips; 37.135 seconds |
| Required checks | Shell syntax, read-only plans, release/license guard and diff check passed |

Controls cover wrong subjects, unknown qualifiers, negation, cross-paragraph and
cross-page combinations, stale sources, complete wrapped PDF items and literal
matches. The additional set remains a diagnostic set, not an independent blind
benchmark; source documents and the outstanding failure were already known.

Concurrent synthesis/parser/evaluator edits in the shared checkout were preserved.
Final inference runs used a fixed, hashed code snapshot; no evaluation model
override was supplied. Code hashes were stable throughout the final full test
suite. Evaluation clients were OS-restricted to localhost; physical network
disconnection is not claimed. The pre-existing local Ollama service was left
running. No new service, model or generation configuration was introduced.

## Resource, license and offline reproduction

The user approved the [bounded acquisition plan](M8_CONCEPT_RETRIEVAL_PLAN.md).
The official Princeton database archive was 10,518,425 bytes, below its 20 MB
cap. The two staged noun files total 20,086,935 bytes. Archive and member hashes
are recorded in [aggregate evidence](evidence/m8/concept-retrieval.json). These
are downloaded-byte identity checks, not an independently published checksum.

The [WordNet license](https://wordnet.princeton.edu/license-and-commercial-use)
is preserved in the dictionary headers and [local notice](third-party/WordNet-LICENSE.txt).
Its [documented format](https://wordnet.princeton.edu/documentation/wndb5wn) is read
with standard-library code. No downloaded program was executed. The release
inventory now records this optional data dependency and verifies its notice hash.

Verified data is staged at `models/lexical/wordnet-3.0` on the SSD, including the
isolated evaluation workspace. No host installation or semantic-index setting
was changed. Memory mapping avoids loading the full dictionary into Python
objects; exact resource costs on the M1 have not been measured. Missing, corrupt
or symlinked data disables the fallback and preserves literal retrieval.

To restage from the retained local archive while offline, run from the checkout
with the verified Python environment:

```sh
python3 scripts/stage_lexicon.py installers/wordnet/WNdb-3.0.tar.gz
```

The helper verifies the archive and allowlisted members before writing, refuses
unsafe destinations, skips an already-verified copy, and never overwrites a
different existing copy. A failed partial stage is preserved for inspection and
cannot pass the runtime hash checks. The dictionary and source archive remain
ignored local assets; code-only Git clones and the configuration/projects backup
do not include them. The verified archive is retained in `installers/wordnet`
alongside other staged offline assets. Copy it when preparing a new SSD.
The current SSD copy is ready for the M1 to use.

## Remaining acceptance

The retrieval score is complete for the frozen set, but M8 is not complete.
Final answers still include false refusals, wrong speaker attribution and missing
edition differences; some omit requested details or strengthen optional wording.
Human source review, synthesis correctness, hosted CI and seven actual M1 days
remain open. [Evidence](evidence/m8/concept-retrieval.json) records these failures
separately; private raw excerpts and answers stay outside Git. Changes are
uncommitted and have not been pushed. Repository privacy and runtime settings
remain unchanged.
