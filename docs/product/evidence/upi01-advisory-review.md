# UPI-01 advisory gate follow-up

PR #31's push and pull-request advisory jobs exited 2 without showing their
saved report. An online reproduction against PR head `8d7d792` reported
`Reviewed build inputs changed; recheck advisory reachability`, with two raw
advisory matches. The workflow checksum was stale.

## Scope review

Compared with baseline `a1f4ad2`, the only changed input bound by
`config/dependency-advisory-review.json` is `.github/workflows/ui-tests.yml`:
it appends `python3 scripts/check_product_contracts.py` after the build and
license checks. The npm bootstrap, tool artifact, Node pin, package manifest,
lockfile, npm install/build commands, environment isolation and flags are
unchanged.

The added checker runs local Python fixture adapters, the existing TypeScript
compiler directly through Node, and a local Node fixture runner. Its generator
uses Python pathlib globbing, not npm glob/minimatch. It does not invoke npm,
add lifecycle hooks/workspaces, install dependencies or accept remote patterns.
This leaves the reviewed npm command paths unchanged. The workflow binding is
refreshed from `a0238403a4f4e86e55a719b26875935c4dee9005d9d4c14b0b614dcd9b5c09da`
to `d25109ec8fbd93b52ac5a8c7d9bb524202f0b525607188fe09bc1dac4790de10`.

The original reachability execution evidence, advisory classifications and
2026-12-13 expiry remain unchanged. This follow-up is a static scope review,
not a new instrumentation run or a claim that the tool has no advisories.
New advisory matches, changed inputs, expired reviews and incomplete network
checks still block CI.

## Regression protection

The offline suite now checks the repository's bound input hashes, catching
this drift without an OSV request. When `--output` saves a full audit report,
the CLI also prints its status, counts and sanitized error to the job log.
Tests cover the visible incomplete diagnostic and unchanged exit codes/report
contents for passing and blocking audits.

Validation uses disposable fixtures and existing local dependencies. The
online check transmits only public package coordinates to OSV; no content,
credentials or local paths are sent. No dependency or runtime settings change.

## Observed validation (2026-11-15 UTC)

Python 3.13.7 / Node 25.2.1, using a temporary source copy and existing local
frontend/PDF dependencies; no packages installed. Commands run from that copy
unless noted:

| Command | Result |
| --- | --- |
| `python3 -m unittest discover -s tests -p test_dependency_audit.py -v` (fix worktree) | 20 passed; the new binding test failed on the stale checksum before the fix |
| `PYTHONPATH=/private/tmp/upi01-python-deps python3 -m unittest discover -s tests -v` | 330 run; the previously recorded maps JSON-capture error recurred |
| `PYTHONPATH=/private/tmp/upi01-python-deps python3 -m unittest discover -s tests -p test_maps.py -v` | 5 passed |
| `PYTHONPATH=/private/tmp/upi01-python-deps python3 scripts/run_ci_tests.py --report /private/tmp/pr31-fix-ci-report.json` | 330 passed; zero failures/errors/skips |
| `python3 scripts/check_product_contracts.py --tsc /private/tmp/offline-kit-upi01-validation/frontend/node_modules/typescript/bin/tsc` | 72 shared vectors passed |
| `bash -n bootstrap.sh` | Passed |
| `make plan` | Passed; read-only |
| `make content-plan PROFILE=starter` | Passed; read-only |
| `python3 scripts/audit_dependencies.py --root . --online --policy config/dependency-advisory-review.json --output /private/tmp/pr31-audit-after.json` (fix worktree) | Exit 0; 217 package/version coordinates, two retained reviewed tool matches, zero blocking matches; checked at 2026-11-15T01:39:57Z |
| `git diff --check` | Passed |

The initial generic unittest failure remains disclosed; the strict CI runner
and isolated maps suite passed. No maps implementation changes are included.
