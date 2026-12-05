# M5 Bergamot migration specification

**Status (2026-11-17):** Node 22.23.5 local-model WASM compatibility, opt-in Python sidecar, package preparation, and disposable fake-SSD CLI acceptance passed on the development M5. Four glossary-assisted cases have been reviewed (three scored 10/10; the fourth scored 9.5/10). Expanded ambiguity contrasts exposed additional unassisted errors. Bergamot/Mozilla MPL-2.0 notices are reviewed and recorded; OS-level network denial and target-M1 acceptance remain open.
**Scope:** Replace Argos as the active translation engine for the reviewed English↔Spanish pair with the tested Bergamot WASM engine, while preserving the existing CLI and Python service contract.

## Problem

OFFLINE-KIT currently exposes translation through the Argos adapter in `scripts/ai.py`, but the complete Argos setup has not been validated within the project's transfer limit and its English→Spanish package license is unresolved. In the blind eight-item English→Spanish review, the user preferred Bergamot on four items, Argos on two, and tied two; the mean scores were 9.13/10 for Bergamot and 8.75/10 for Argos. Bergamot has a working local WASM evaluation path, but it still needs a supportable Node package, application integration, and acceptance on the actual 8 GB M1.

## Goals

1. Keep `make translate`, `make translation-status`, and their Python-facing behavior while moving execution behind a local Bergamot adapter.
2. Translate directly in both `en-es` and `es-en` using only the staged, hash-verified Mozilla models. Make no runtime model or registry requests to the internet.
3. Report a clear unavailable-pair or missing-runtime error, without pivoting, downloading, or silently switching engines.
4. Complete the same offline translation workflow on the target M1 and publish measured latency, peak memory, and installed footprint before making Bergamot the default.

## Non-goals

- Adding Italian, Portuguese, or other language pairs in this slice. Add pairs only after model licensing, size, direction, quality, and target-memory review.
- Training or fine-tuning translation models.
- Building the native Bergamot C++ engine for macOS. The native source build failed with bundled legacy dependencies; the WASM runtime is the evaluated path.
- Keeping Argos as an automatic fallback. There must be one explicit engine for a configured pair.
- Changing unrelated AI, semantic-search, Maps, or product UI behavior.

## User stories

- As an offline-kit user, I want to translate English and Spanish in either direction after setup so I can use the feature with no internet connection.
- As a CLI user, I want existing translation commands to keep working so the engine change does not require a new workflow.
- As a maintainer, I want runtime and model versions, hashes, license notices, and resource measurements pinned so I can reproduce and support the feature.

## Proposed architecture

Keep Python as the stable command and service boundary. Add a single persistent, lazily started Node sidecar that hosts `@browsermt/bergamot-translator` in WASM and communicates with Python over a versioned JSON-lines protocol on stdin/stdout. Python sends only `{id, from, to, text}` requests; the sidecar returns `{id, text}` or a structured error. Logs go to stderr. Start the process on the first translation, keep it warm for subsequent calls, and stop it with the parent application. Reuse the already provisioned Node 22.23.5 arm64 host runtime rather than relying on an ambient Node installation.

The sidecar uses a custom local model backing. It loads only the named pair's three staged Mozilla files from a path confined to the mounted SSD, verifies the manifest SHA-256 values before decompression, and supplies the decompressed buffers to Bergamot. The backing must not call the package's default registry or model fetcher. Missing or corrupt assets fail closed with an actionable status/error. Do not enable pivoting.

The tested npm release is `@browsermt/bergamot-translator` 0.4.9 (MPL-2.0). It loaded both staged Mozilla model directions under Node 22.23.5 in a temporary M5 harness. The package worker needed a CommonJS module-type shim in the test copy. The host was an M5, not the target M1, and the shim still needs a reproducible packaging decision before integration. See the [Node 22 compatibility evidence](evidence/translation/M5_NODE22_COMPATIBILITY.md). If the package cannot be supported with a minimal, documented, hash-pinned shim, evaluate a maintained Mozilla-compatible WASM distribution before switching engines.

## Requirements and acceptance criteria

### P0 — Runtime compatibility spike — component portion passed

- Both staged model directions loaded and translated under Node 22.23.5 arm64 on the development M5. The harness completed all eight shared fixture items in each direction with JavaScript fetch guarded against remote access.
- The worker reused its process across directions. `freeTranslationModel` removed the direction from the worker registry, but process RSS remained at its high-water level; maximum observed RSS was about 636.2 MiB. Measure and budget this behavior on the target M1.
- OS-level network denial was not verified because the host rejected `sandbox-exec` before the run. Component shutdown/error behavior and Python CLI handling are not covered by this component spike. The worker shim is now reproducibly applied by the preparation script. Bergamot/Mozilla MPL-2.0 notices are reviewed; actual release-bundle inclusion and source availability remain packaging checks.

### P0 — Python adapter and CLI contract — implementation in progress

- Keep the `make translate FROM=... TO=... Q=...` and `make translation-status` command forms.
- Keep Python responsible for pair allowlisting, text validation, timeout handling, child-process lifecycle, and user-facing errors. Do not send arbitrary filesystem paths from a caller to Node.
- A missing Node runtime, unavailable pair, missing file, hash mismatch, invalid request, or sidecar crash returns a clear nonzero/error result and leaves the input text unchanged.
- The JSON-lines protocol supports Unicode, embedded newlines in text, request IDs, malformed input rejection, and bounded request/output sizes.
- An optional, pair-specific user glossary can protect exact source terms/phrases and restore explicit target wording. Longest phrases take precedence; lost or altered markers fail closed. Glossaries are never applied implicitly.
- `translation-status` reports engine version, model versions/directions, asset presence/integrity, and runtime availability without starting a network request.

### P0 — Offline model handling and safety

- Support only the direct `en-es` and `es-en` model pairs in this slice. Requests for other configured pairs report unsupported/unprovisioned status.
- Load files only below the resolved SSD `models/translation/bergamot/` root; reject traversal and symlink escapes.
- Verify each staged artifact against the tracked [asset manifest](M5_TRANSLATION_ASSET_MANIFEST.md); verify decompressed model hashes against Mozilla's registry before use.
- With networking disabled, complete `en-es` and `es-en` translations from a clean process using only local assets. No user text, model metadata, or runtime telemetry leaves localhost.
- Keep downloads in a separate explicit provisioning operation. Translator, status, and startup paths never download or update models.
- Preserve MPL-2.0 engine/model notices in the product's third-party notices. For executable distribution, include the license text, preserve upstream notices, and provide corresponding source by reasonable means.

### P0 — Target M1 acceptance

- On the actual 8 GB M1, record sidecar cold start, first translation, warm latency, maximum RSS/memory pressure, installed footprint, and behavior when switching directions.
- Run the eight-item fixture in both directions offline. The en→es blind review and es→en review are recorded. The original no-glossary review includes two material es→en errors. The user scored four explicit glossary-assisted corrections: three at 10/10 and one at 9.5/10. A follow-up contrastive set covers *banco*, *para*, *como*, *bajo*, and *vino*: phrase-scoped controls preserve the sampled senses, while unassisted examples expose further failures. See the [ambiguity-context review sheet](evidence/translation/M5_AMBIGUITY_CONTEXT_REVIEW.md). Do not claim broad es→en quality acceptance from these samples.
- Engineering and product must set the maximum acceptable additional memory budget before this gate. The current Node 22 M5 run peaked at about 636.2 MiB while loading directions sequentially in one worker. This is a reference measurement, not an M1 acceptance threshold; a different workload or simultaneous model residency can change the peak.
- The sidecar releases or bounds memory when switching directions; if the library cannot unload a pair safely, either recreate the worker between directions or document and pass the measured two-model memory budget.

### P1 — Operational hardening

- Add restart/backoff handling for a crashed sidecar without retrying a failed translation indefinitely.
- Record local diagnostic status without recording translated text.
- Add additional language pairs only with individually reviewed licenses, source URLs, sizes, checksums, and target-device measurements.

## Success measures

- **Quality evidence:** en→es blind review mean is 9.13/10. The es→en no-glossary baseline mean is 8.63/10 and identifies two material item-level errors; the reviewer re-scored three explicit glossary-assisted items at 10/10 (combined eight-item mean 9.81/10). This evidence covers only the reviewed glossary terms; no claim applies to other ambiguous terms or unreviewed pairs.
- **Offline correctness:** 100% of fixture requests in both supported directions succeed from staged files with external network access blocked; zero remote registry/model fetch attempts.
- **Integrity:** every staged file matches its pinned SHA-256 before the runtime consumes it.
- **Compatibility:** existing CLI command shapes and clear error behavior are preserved.
- **Resource acceptance:** target-M1 measurements fit within a memory budget approved before the run; report observed values and the test workload.

## Phasing

1. **Spike:** component compatibility under Node 22.23.5 is recorded in [M5 Node 22 compatibility evidence](evidence/translation/M5_NODE22_COMPATIBILITY.md). Package freshness, reproducible worker-shim preparation, and Bergamot/Mozilla notice evidence are recorded.
2. **Adapter:** Python-managed persistent sidecar, bounded JSON-lines requests, local manifest-backed asset loading, fail-closed hash verification, and deterministic npm package preparation are implemented. Complete CLI/service boundary acceptance; keep `en-es` and `es-en` explicit.
3. **Acceptance:** run CLI/service, shutdown, error, hash, offline, quality, and resource checks in a temporary fake-SSD environment, then repeat the required measurements on the physical target M1.
4. **Cutover:** after acceptance, make Bergamot the active `config/ai.json` runtime for these two pairs, update provisioning/third-party notices, and document unsupported pairs. Remove Argos from the active path only after the cutover passes; do not distribute the unresolved Argos package.

## Open questions

- **Engineering:** Can the tested Bergamot package and worker shim be packaged reproducibly with the MPL text, preserved notices, and corresponding source access, or should a maintained Mozilla-compatible WASM distribution be pinned?
- **Product/engineering:** What is the maximum acceptable additional RSS/memory-pressure budget on the 8 GB M1?
- **Engineering:** Should pair changes unload the old model from the WASM worker or restart the worker to bound memory? Measure both before choosing.
- **Legal/engineering:** Before external redistribution, confirm the actual bundle contains the MPL-2.0 text, upstream notices, and source-access information; the notice basis review is documented, but no translation runtime bundle is currently released.
- **Product:** Are other language pairs required for the first Bergamot cutover, or can they remain explicitly unprovisioned until separately reviewed?

## Dependencies and references

- [Evaluation plan and current findings](M5_TRANSLATION_EVALUATION.md)
- [Runtime/model asset manifest](M5_TRANSLATION_ASSET_MANIFEST.md)
- [Blind English→Spanish review](evidence/translation/M5_EN_ES_BLIND_REVIEW.md)
- [Spanish→English quality review](evidence/translation/M5_ES_EN_REVIEW.md)
- [Bergamot mitigation spike](evidence/translation/M5_BERGAMOT_MITIGATION_SPIKE.md)
- [Translation third-party notice review](evidence/translation/M5_TRANSLATION_NOTICE_REVIEW.md)
- [Bergamot WASM API and Node worker behavior](https://github.com/browsermt/bergamot-translator/blob/main/wasm/module/README.md)
- [Bergamot npm package and MPL-2.0 license](https://www.npmjs.com/package/@browsermt/bergamot-translator)
- Existing Python adapter and command contract: `scripts/ai.py`, `config/ai.json`, and the `translate`/`translation-status` Makefile targets.
