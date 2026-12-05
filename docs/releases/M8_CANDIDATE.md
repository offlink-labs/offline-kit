# OFFLINE-KIT M8 — private unreleased candidate

Prepared 2026-11-14. **Acceptance pending; no version or release tag assigned.**
The accepted private release remains [v1.3.0](v1.3.0.md). This document describes
the M8 candidate and its remaining limits; it is not a release announcement.

## Candidate changes

- Bounded retrieval preserves relevant source blocks, nearby continuation,
  qualification, dialogue context and explicit Python edition comparisons.
  Context budgeting retains the terms that justified retrieval.
- Optional verified WordNet 3.0 noun data improves natural-language concept
  matching without enabling a vector index or changing runtime defaults.
  The frozen 24-case set reaches **19/19 supporting-context checks in two
  final runs** and retains all five intended refusals. This measures retrieval,
  not factual correctness of generated answers.
- Incomplete model generations are rejected, and evaluation records distinguish
  retrieval, completed responses, refusals and answer-quality findings.
- Source/provenance review and everyday-M1 measurement workflows support the
  remaining acceptance work. Synthetic/development results remain identified.
- Dependency auditing now validates and excludes only the reviewed WordNet
  noun-data record from npm/PyPI advisory queries. Unknown/malformed dependency
  records still fail closed; applicable registry advisories still block.

See [M8 results](../M8_RESULTS.md),
[concept retrieval](../M8_CONCEPT_RETRIEVAL.md) and
[release readiness](../M8_RELEASE_READINESS.md) for evidence and commands.

## Unresolved acceptance and limits

Synthesis quality remains below acceptance. The approved Qwen3 4B candidate
improved several answers and passed the ten direct controls in two repeats,
but still omitted identity/qualifications and contradicted a version comparison.
The original set retained 19/19 supporting contexts; separately frozen fresh
questions reached only 1/5 answerable contexts. These results do not establish
an acceptable replacement or everyday question coverage. The default model and
runtime settings stay unchanged.

The user approved the original 24 reference targets and stored-edition scope.
Generated-answer acceptance, candidate M1 measurements and seven actual M1
trial days remain open. See [candidate findings](../M8_NEXT_CANDIDATE.md) and
[additional findings](../M8_ADDITIONAL_CANDIDATE_RESULTS.md).

A fresh OSV lookup checked 217 registry queries with zero blocking matches and
two retained reviewed tool matches. Shell/plans, release/license checks and
disposable rollback to `v1.3.0` passed. The final review also fixed requested
editions being crowded out of comparisons. After that fix, **374 tests passed
in 37.213 seconds** with zero failures, errors or skips under OS network denial.
[Final evidence](../evidence/m8/final-validation.json) binds source hashes and
check results. Private PR #29
tracks hosted validation for each pushed head; acceptance remains open.

The working set is a bounded selection of existing book/checklist material and
official Python pages; it does not certify whole-library coverage. Raw maps and
ZIM content are metadata-only in SQLite, with separate native-reader workflows.
Unknown verification dates and stale/currentness limits remain visible.
Medical/current travel guidance is outside answer acceptance.

The latest strict-AND vector/FTS fusion experiment retrieved 7/8 exact anchors,
with no lexical candidates. An OR-lexical plus vector development probe later
retrieved 8/8 anchors on that same exposed set, but all four unsupported controls
still ranked related sources. On a separate user-reviewed holdout, the same
candidate reached only 6/8 exact anchors and again ranked related sources for
all four controls. No answers were generated and no semantic adapter was
integrated. Broad retrieval remains unresolved.

Two source-first paragraph-aware prototypes were also rejected on reviewed
fresh holdouts: 5/8 and then 7/8 exact anchors. The latest reached 8/8 target
sources but remained below the 90% exact-anchor gate and retrieved related
sources for all four unsupported controls. No answers were generated or
production changes integrated. The M1 trial remains deferred.

The accepted M7 small-workload measurement reached warning memory pressure and
629.13 MiB swap growth. That remains a known limitation, not an M8 measurement.
No new M1 performance result is inferred from development-M5 work.

Two npm build-tool advisories remain under the exact applicability review
expiring **2026-12-13**; they are reviewed unreachable for the bound build,
not patched. Changed inputs or expiry require renewed review.

## Backup and rollback

The private project/configuration backup refreshed on 2026-11-14 verified and
restored **16 files / 142,665 bytes**, with all hashes and restored file modes
matching. It resides on the separate encrypted internal volume; source and
production catalog were unchanged. See the readiness record for its identity.

Standard backup excludes toolkit source, downloaded content, model weights,
installers, derived catalogs and UI conversations. It also excludes the staged
WordNet noun files and retained WordNet archive. Preserve those assets separately
for complete offline reconstruction; do not attach them or private recovery
files to the source release. Use disposable rollback validation against
`v1.3.0` before promoting the final candidate.

## Privacy and licensing

Repository and candidate stay private. Original code remains **AGPL-3.0-only**.
WordNet, fonts, dependencies, tools, models and downloaded content retain their
own licenses; the reviewed WordNet notice is tracked in
[third-party notices](../../THIRD_PARTY_NOTICES.md). Raw private answers,
conversation data and original downloaded content stay outside Git. Baseline
offline behavior continues to use local assets and loopback services.
