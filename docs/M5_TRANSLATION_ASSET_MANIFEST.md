# M5 translation evaluation assets

This manifest records the exact artifacts staged locally for the bounded English-Spanish comparison. Model files are ignored by Git and live under `models/translation-evaluation/`; do not commit them. The Bergamot/Mozilla MPL-2.0 notice basis is reviewed, but the actual distribution bundle must still include the license text, preserved notices, attribution, and corresponding source access before any external redistribution. Each downloaded file is below the repository's 100 MB per-file transfer cap.

## Mozilla Translations / Bergamot

**Registry snapshot:** `2026-11-16T00:47:04Z` from [Mozilla's published model registry](https://storage.googleapis.com/moz-fx-translations-data--303e-prod-translations-data/db/models.json). The Mozilla Translations repository distributes its model files under MPL-2.0. Engine source evaluated: Bergamot v0.4.5, commit `05a87784973b6e1cc591f1f1a9a05c5873d9971e`.

The upstream model-license statement was clarified in [Mozilla Translations PR #1454](https://github.com/mozilla/translations/pull/1454), merged 2026-08-13, after maintainer confirmation in [issue #1434](https://github.com/mozilla/translations/issues/1434). See the [translation notice review](evidence/translation/M5_TRANSLATION_NOTICE_REVIEW.md) for the package-specific notice and source-access follow-up.

| Direction | Registry model | Artifact | Compressed bytes | Compressed SHA-256 |
|---|---|---|---:|---|
| en→es | `retrain_hr_fix_names_CUAEXUHoQum_cFqh-ZAryw` | `model.enes.intgemm.alphas.bin.gz` | 22,698,792 | `fe4025fde24a4d5f80533cfb7acd53d0eb7f194dfc2d8f427f0d4563cfb6ac06` |
| en→es | same | `lex.50.50.enes.s2t.bin.gz` | 2,265,250 | `37a067966f28ff0ba430fddb7412bc5b07afa2cd2fd5a46d9ad74045a1a06380` |
| en→es | same | `vocab.enes.spm.gz` | 409,312 | `ae2760c04bc6eb5362b16e5c2f145c376bb04bac421c33ba3c0766805e6f03b3` |
| es→en | `retrain_hr_HbNjJ60BTwmVTbhfFxuduA` | `model.esen.intgemm.alphas.bin.gz` | 23,288,494 | `54247f1e057180bca1d404dfd5c12836f65bc96cef7af98e59e55acb8bd093b1` |
| es→en | same | `lex.50.50.esen.s2t.bin.gz` | 2,543,246 | `3d7856bfa3b12804bdc80f12fd828fd9062c462113ab73fbf87c5c3b68420813` |
| es→en | same | `vocab.esen.spm.gz` | 409,312 | `1658b529b8858cf2e1e8cef2c4e2d69654d77b5f714ac52205864b336dfeb3ee` |

Combined compressed size is 51,614,406 bytes (49.2 MiB). Both uncompressed model files were checked against the registry's SHA-256 and size fields:

- en→es: 31,561,787 bytes; `3b1c399511c01c84c36fae5c0524df44096288efdc8236e182b5c97d7ad2244c`
- es→en: 31,561,787 bytes; `4aed7734152ae0045d1a69ae49c86cfda18f53c61f90e95e1d1de1c7c7c3b033`

Mozilla reports FLORES200-plus scores for the staged releases: en→es BLEU 27.5229 / chrF 56.144 / COMET22 0.8540; es→en BLEU 26.8500 / chrF 58.0639 / COMET22 0.8572. These are reference scores from Mozilla's dataset and are not directly comparable with scores from another package or corpus.

**WASM runtime:** [`@browsermt/bergamot-translator` 0.4.9](https://www.npmjs.com/package/@browsermt/bergamot-translator), MPL-2.0, npm tarball `browsermt-bergamot-translator-0.4.9.tgz`, 1,852,075 bytes, SHA-256 `9011be93222d839d7448ffdf00549d53ce8f541fd782ffc79779d1756397c41f` (npm integrity `sha512-bNuuCwM/JnsIYQCKXcYKFT4Qc5vLMoB8Nbvz8ReIgs7xzebK8Sa+R8iEK8mLvNBe/WaZ6zrPaUQilLsRT/ea8Q==`). Unpacked size is 5,314,609 bytes. This is the 0.4.9 npm release; its upstream npm listing shows it was published four years ago. The package works with the staged Mozilla model artifacts in the local evaluation harness. A Node 25 worker module-type shim was needed in the ignored test copy because its worker uses CommonJS `require` while the package declares ESM. The shim is not a product integration patch.

## Argos Translate

| Direction | Package | Source | Bytes | SHA-256 | License review |
|---|---|---|---:|---|---|
| en→es | package 1.0, `translate-en_es-1_0.argosmodel` | [official Argos package URL](https://argos-net.com/v1/translate-en_es-1_0.argosmodel) | 87,503,191 | `d698d0ef87ad70d5d184b7fa6965905bf4368f09a2bb9ffb165a79bac96af0c4` | Argos maintainer states `.argosmodel` binaries use the same MIT/CC0 license, but the archive has no license field/file and public follow-up questions about package-wide scope, training data, and embedded component notices remain unanswered. Evaluation only; do not redistribute. See [Argos issue 533](https://github.com/argosopentech/argos-translate/issues/533). |
| es→en | indexed package 1.9, `translate-es_en-1_9.argosmodel` | [official Argos package URL](https://argos-net.com/v1/translate-es_en-1_9.argosmodel) | 285,208,831 | not fetched | Exceeds the 100 MB per-file limit. |

The English-Spanish archive expands to 96,243,365 bytes. Its model metadata declares package version 1.0 and directions `en`→`es`, with no license field. It is staged for evaluation only, not distribution.

## Runtime notes

- Argos evaluation environment: Argos Translate 1.11.0, CTranslate2 4.9.0 ARM64 wheel, CPython 3.13.7 ARM64. A full default install was not completed because the dependency resolver selected a 138.6 MB Torch wheel, beyond the transfer cap. A model-only pass is described below.
- Argos model-only pass: eight en→es fixture items translated with Argos 1.11.0 and CTranslate2 4.9.0. A test-only single-sentence boundary stub was used, so these results do not validate Argos's full default runtime or its offline sentence-boundary path. First item took 151 ms; the other seven had a 64 ms median; one repeat of the first item took 73 ms. Python's process maximum RSS was 185,942,016 bytes (177.3 MiB) on this M5. This differs from `resource.getrusage` units on Linux; interpret only as this host's process observation.
- Bergamot evaluation: official npm/WASM runtime 0.4.9, Node.js 25.2.1 arm64, with a custom backing reading only staged local Mozilla files. The custom backing's network fetch method throws, and both directions translated all eight fixture inputs successfully. Cold first input was 1,004 ms en→es and 383 ms es→en; warm medians were 28 ms and 25 ms respectively. Node's maximum RSS was 859,760 KiB (about 840 MiB) after loading both directions in one process. This is a host observation, not target-M1 acceptance. The run used a local worker-module shim described above.
- Bergamot native-source evaluation: v0.4.5 at the commit above. CMake configured for native arm64, but the upstream native build did not complete with the host's current Apple Clang due to bundled legacy SentencePiece, zlib, and FAISS issues. The WASM path succeeded without needing that native build.
- The host used for this research is an Apple M5 with 24 GB RAM. It is not the target 8 GB M1, so it cannot close target-device acceptance.
