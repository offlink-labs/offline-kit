# Bergamot Node 22 compatibility spike

**Date:** 2026-11-16  
**Result:** Pass for staged local-model WASM compatibility on the development M5. This does not close application integration or target-M1 acceptance.

## Environment and inputs

- Host: Apple M5 MacBook Air, arm64, 24 GB RAM; this is not the 8 GB target M1.
- Runtime: Node.js 22.23.5, darwin-arm64. The official Node archive SHA-256 was `e7131995759b61a0170b646010d2ad35a5d37b4cb0d471f3e8317eac6f742f3d`, matching the provisioning manifest. It was extracted in `/private/tmp`; no system runtime was changed.
- Translator: `@browsermt/bergamot-translator` 0.4.9. Staged npm tarball SHA-256: `9011be93222d839d7448ffdf00549d53ce8f541fd782ffc79779d1756397c41f`.
- The package worker needed a CommonJS module-type shim in the temporary local test copy because its worker uses `require` while the package declares ESM. Shim SHA-256: `dbf8353f77358bc12169b7bb7301e1978d5b503e002ee927229a8993672818fc`. No upstream package files or project runtime files were changed.
- All six staged Mozilla model artifacts (three per direction) passed compressed and decompressed SHA-256 checks against the local asset manifest before the run.

## Procedure and result

A temporary harness loaded the staged translator package and model files directly from the local evaluation directory. It replaced remote fetches with a throwing guard and also ran Node with a global fetch guard imported into the main and worker threads. In one persistent translator/worker, it translated all eight shared fixture inputs English→Spanish, freed that direction through the worker API, then translated all eight Spanish→English inputs. It checked the model registry after each unload and removed the backing buffer cache entry.

All 16 translations completed. Both directions loaded successfully, repeated requests reused the worker, and the API reported the freed direction as no longer loaded before the next direction was used. The observed times were:

| Direction | First translation | Warm median |
|---|---:|---:|
| English→Spanish | 495.95 ms | 22.00 ms |
| Spanish→English | 253.12 ms | 18.65 ms |

Observed process RSS was about 659.7 MB after loading English→Spanish and 667.1 MB after loading Spanish→English sequentially. Maximum RSS across the run was 651,472 KiB (about 636.2 MiB). Calling `freeTranslationModel` did not lower process RSS; it appears the WASM worker retains its high-water memory for reuse. These are M5 reference values, not M1 acceptance measurements or a production sidecar benchmark.

## Limits and next gates

- The operating-system sandbox attempt failed before execution with `sandbox_apply: Operation not permitted`. The successful run used a fetch guard, so it demonstrated no remote fetch through the tested JavaScript fetch path; it did not prove network isolation at the OS level.
- This was a component harness, not the Python-managed sidecar, existing CLI/service contract, or full SSD provisioning workflow.
- The CommonJS shim is a compatibility requirement of the tested package copy and needs a documented, reproducible packaging decision before integration.
- The target 8 GB M1 was not available. Repeat the complete offline workflow there and decide the acceptable memory budget before adopting Bergamot as default.
- The existing blind quality review covers English→Spanish only. Spanish→English quality still requires review.

## Follow-up: Python sidecar integration

The opt-in Python adapter and JSON-lines sidecar were then exercised in a disposable fake-SSD root containing copies of the already staged Node 22 runtime, package, manifest, and six model artifacts. The adapter processed the complete eight-item fixture in both directions through one persistent sidecar (16 requests total) in 3.71 seconds. The sidecar disabled `fetch`, used the local-only model backing, and verified compressed and decompressed hashes before loading. The staged npm archive was also re-prepared from its pinned SHA-256; the worker shim digest matched the recorded patch. The temporary fake-SSD directory was removed after the run.

Focused checks passed: `python3 -W error::ResourceWarning -m unittest tests.test_ai tests.test_bergamot -v` (13 tests), `python3 -m py_compile scripts/ai.py scripts/bergamot.py scripts/prepare_bergamot_runtime.py`, and `node --check scripts/bergamot-sidecar.mjs`. The pre-existing AI tests emitted ignored SQLite `ResourceWarning` messages after completion; there were no failing tests. This validates the opt-in adapter contract on M5, not a target-M1 CLI cutover or OS-level network-isolation claim.

See the [Bergamot migration spec](../../M5_BERGAMOT_MIGRATION_SPEC.md) and [translation evaluation](../../M5_TRANSLATION_EVALUATION.md) for remaining implementation and acceptance gates.
