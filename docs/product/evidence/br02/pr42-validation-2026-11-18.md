# PR #42 focused validation follow-up — 2026-11-18

Base: `f1339812a28729f87ade9ec87361d5b68b6df5b7` (`codex/br-offlink-ui-main`).
Follow-up branch: `codex/br02-pr42-validation`.

Changes: sidebar grid column uses `12.5rem` instead of `200px` so it scales at
200% text; both Python CI install jobs run `python -m pip check`. Existing
PR #42 dependencies and application behavior are preserved.

M5 MacBook Air / 24 GB is the approved target for this UI slice. VoiceOver
spoken announcements are deferred, not passed; VoiceOver remains off. Live
map-package validation and BR-03 remain separate gates. No deployment or merge
is authorized by this validation.

Fresh local validation: a new Python 3.12.16 venv at
`/private/tmp/br02-pr42-clean-ci` installed only `requirements-ci.txt` with
`python -m pip install --require-hashes --only-binary=:all: -r requirements-ci.txt`.
`python -m pip check` passed. `python scripts/run_ci_tests.py --report
/private/tmp/br02-pr42-tests.json` passed **467 tests in 27.623 seconds**, zero
failures, errors or skips. This is the focused branch's count, distinct from
the 484 tests on the historical branch.

`python scripts/check_release.py --root .` passed (593 tracked source files,
262 dependency records, 3 font notices, no issues). The synthetic
`python scripts/validate_release_rollback.py --baseline c142608 --report
/private/tmp/br02-pr42-rollback.json` passed. `bash -n` passed for bootstrap,
eject, offline serving and mount scripts; `make plan` and
`make content-plan PROFILE=starter` passed without downloads or data changes.

Hosted results are pending publication. Historical evidence
from `c43e5c1` is explicitly labeled separately and must not be treated as a
result for this branch. Temporary fake-drive fixtures protect the physical SSD.
