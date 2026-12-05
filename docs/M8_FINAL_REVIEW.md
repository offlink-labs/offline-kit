# M8 final code review

Review date: 2026-11-14. Scope: implementation changes against `origin/main` in
`scripts/ai.py`, `index.py`, `lexicon.py`, `stage_lexicon.py`, `evaluate_m8.py`,
`m8_trial.py`, and `audit_dependencies.py`, with their meaningful regression tests.
This bounded review is not a model-answer acceptance or a security certification.

## Finding and fix

**P2: API-version comparisons could omit a requested edition.** The query rewrite
retrieves the named API for comparison, but global file and passage caps could
select only the older edition. A temporary synthetic catalog with four distinct
older-edition documents and one eligible newer-edition document reproduced this.
The existing context builder could also silently drop one edition when allocating
the final shared character budget, then send the incomplete comparison to inference.

The fix in `scripts/ai.py`:

- Bounds the candidate pool separately for each requested edition (32 candidates
  per edition) so one edition cannot consume the other's candidate slots.
- Reserves an eligible passage for each requested edition using the shared final
  character budget, including citation overhead and passage separators.
- Adds further passages only when all selected passages still fit and requested
  edition coverage survives.
- Refuses when the chunk cap, final budget, missing sources, stale sources, or
  passage eligibility prevent coverage. The shared context builder also checks
  coverage after applying its final budget, protecting inference and evaluation.

`tests/test_m8_version_coverage.py` uses invented source text and temporary SQLite
catalogs. It covers forty older-edition candidates crowding one newer edition,
missing/stale editions, insufficient chunk capacity, citation overhead, choosing
a budget-eligible alternative, and context-builder coverage after budget reduction.
Refusal tests use a forbidden fake opener; no actual model service is contacted.

The configured model, chunk cap, context-character cap, output limit, and runtime
settings are unchanged. The per-edition candidate bound can still cause a refusal
if all first 32 candidates for an edition are ineligible; it cannot authorize an
incomplete comparison. Passage presence does not prove factual entailment or
generated-answer correctness.

## Validation

Commands were run from the SSD source checkout, with all regression data confined
to temporary directories and bytecode writes disabled. The initial six-test
regression run before the fix had two failures and three errors exposing attempted
inference on incomplete evidence; one alternative-budget test already passed.
All six passed after the fix. A seventh final-budget defense test was then added.

```bash
PYTHONDONTWRITEBYTECODE=1 /private/tmp/offline-kit-release-ci/venv/bin/python -m unittest discover -s tests -p 'test_m8_*.py' -v
PYTHONDONTWRITEBYTECODE=1 /private/tmp/offline-kit-release-ci/venv/bin/python -m unittest discover -s tests -p 'test_ai*.py' -v
PYTHONDONTWRITEBYTECODE=1 /private/tmp/offline-kit-release-ci/venv/bin/python -m unittest discover -s tests -p test_lexicon.py -v
git diff --check -- scripts/ai.py tests/test_m8_version_coverage.py docs/M8_FINAL_REVIEW.md
```

Observed: **50 M8 tests, 11 AI tests, and 9 lexical tests passed**; whitespace check
passed. The broader integration suite and hosted CI are separate checks managed
by the integrating agent. This review found no additional actionable security or
privacy regressions in the bounded scope; it did not execute model inference,
downloads, live M1 hardware tests, or an exhaustive adversarial audit.

Existing candidate results retain their original code snapshots and identities.
They have not been rewritten or relabeled as evidence for this fix. Frozen cases,
source content/catalogs, production settings, and human reference approval are
unchanged. Generated-answer review and remaining M8 acceptance gates stay open.
