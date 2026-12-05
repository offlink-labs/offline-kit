# M1 measurement helper — development evidence

2026-11-14, M5/macOS 26.4.1. Two real Safari/real Ollama synthetic runs passed.
`development-validation.json` binds the final helper/test source hashes to the
second run's five successful browser measurements, memory-counter coverage,
owned-service shutdown and identical SSD/internal reports. It is not M1 evidence.

Validation commands:

```sh
/private/tmp/offline-kit-release-ci/venv/bin/python -B scripts/measure_m1.py --development
sandbox-exec -p '(version 1) (allow default) (deny network*)' /private/tmp/offline-kit-release-ci/venv/bin/python -B scripts/run_ci_tests.py --report /private/tmp/offline-kit-measure-regression.json
/private/tmp/offline-kit-release-ci/venv/bin/python -B scripts/check_release.py --root . --installed-frontend
bash -n scripts/measure_m1.sh bootstrap.sh
make plan
make content-plan PROFILE=starter
git diff --check
```

303 regression tests passed with zero skips in 39.933 seconds under OS network
denial. This includes 16 new tests for sanitization, invalid/missing measurements,
unknown footprint handling, concurrent group peaks, unsafe/corrupt model inputs,
hardware/occupied-port refusal before mutation, and same-origin bounded uploads.
The live development run used local services but did not claim physical network
disconnection. Two synthetic workspaces/model copies remain ignored on the SSD;
no production source, catalog, history, model store or application was replaced.

M1 operation and measurement interpretation are documented in
[M7_MEASUREMENTS.md](../../M7_MEASUREMENTS.md). No new M1 pass, merge or publication
is claimed. Receive and review the user's target-M1 report before changing that gate.

Subsequent target evidence: the [M1 report review](../m7-m1-acceptance/README.md)
closes the then-open measurement gate, retaining warning-pressure and swap-growth
caveats. This directory's original development-only evidence remains historical.
