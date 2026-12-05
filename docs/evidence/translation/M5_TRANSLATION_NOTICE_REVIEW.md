# M5 translation third-party notice review

**Reviewed:** 2026-11-17  
**Result:** Bergamot engine and selected Mozilla model files have an explicit MPL-2.0 notice basis. Preserve the license and source availability when distributing the runtime. The Argos evaluation archive remains outside any redistribution bundle.

## Reviewed artifacts

| Artifact | Exact item | License evidence | Disposition |
|---|---|---|---|
| Bergamot WASM npm package | `@browsermt/bergamot-translator` 0.4.9; tarball SHA-256 `9011be93222d839d7448ffdf00549d53ce8f541fd782ffc79779d1756397c41f` | Pinned local `package.json` declares MPL-2.0; upstream project source has an MPL-2.0 license. | License identified. The staged npm package copy contains no standalone `LICENSE` file; include the MPL text and preserve its notices in any redistribution. |
| Mozilla model artifacts | `en-es` release `retrain_hr_fix_names_CUAEXUHoQum_cFqh-ZAryw`; `es-en` release `retrain_hr_HbNjJ60BTwmVTbhfFxuduA` (six compressed artifacts listed in the [asset manifest](../../M5_TRANSLATION_ASSET_MANIFEST.md)) | Mozilla's README now explicitly says model files are MPL-2.0. A Mozilla maintainer separately confirmed MPL-2.0 for the released weights; documentation change merged as PR #1454. | License identified. Retain Mozilla attribution, license reference, registry IDs, hashes, and asset provenance with any model distribution. |
| Argos comparison archive | en-es package 1.0; SHA-256 `d698d0ef87ad70d5d184b7fa6965905bf4368f09a2bb9ffb165a79bac96af0c4` | Argos maintainer says `.argosmodel` binaries use the same MIT/CC0 licensing. A subsequent public issue asks package-wide coverage, data provenance, embedded Stanza component and attribution questions; no further maintainer resolution was present when checked. The archive itself has no license field or license file. | Retain for local evaluation only; exclude from redistribution. Bergamot remains the proposed future engine, but Argos is still the configured default until migration gates pass. |

## Distribution conditions and limits

- The local Bergamot npm package contains generated JavaScript and WASM but no separate MPL license text. The official [MPL-2.0 text](https://www.mozilla.org/en-US/MPL/2.0/) must accompany a future distribution. Preserve notices and provide recipients a reasonable way to obtain corresponding source for the MPL-covered executable components, as the license requires.
- The runtime preparation and package workflow must carry the upstream source/reference for the exact pinned engine release. Do not treat the package's `license` metadata as a substitute for the license text or source availability.
- Keep the model binaries, uncompressed model files, and Argos archives out of Git. Existing policy limits these local artifacts to ignored evaluation/staging directories.
- Mozilla lists HPLT, OPUS-MT, Bergamot, and other projects among the training pipeline acknowledgements. This pass verified the upstream MPL statement for model files; it did not independently audit every training corpus's provenance or third-party terms. Preserve the upstream acknowledgements and registry/source references, and repeat provenance review before a public or commercial redistribution decision.
- This is an engineering notice inventory, not a legal opinion.

## Primary-source checks

- [Mozilla Translations README](https://github.com/mozilla/translations/blob/main/README.md) states that trained model files are distributed under MPL-2.0.
- [Mozilla issue #1434](https://github.com/mozilla/translations/issues/1434) records a maintainer confirming the released weights use MPL-2.0. The documentation was updated in [merged PR #1454](https://github.com/mozilla/translations/pull/1454).
- [Bergamot source license](https://github.com/browsermt/bergamot-translator/blob/main/LICENSE) and the exact local npm `package.json` identify MPL-2.0.
- [Argos issue #533](https://github.com/argosopentech/argos-translate/issues/533) includes a maintainer statement about MIT/CC0 for `.argosmodel` binaries and later unanswered requests for package-wide scope and embedded component/data information.

## Remaining acceptance

The notice basis for Bergamot and Mozilla models is recorded. Before packaging, ensure the MPL text, unmodified upstream notices, corresponding source path, Node runtime notices, and the model registry/attribution record are present in the actual release bundle. Target-device validation is still open: this host is an Apple M5 with 24 GB RAM, not the target 8 GB M1. The host also rejected the prior OS-level network sandbox attempt before it ran.
