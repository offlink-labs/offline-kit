# M8 answer-validator v6 readiness

The v5 results proposed an evaluation-only answer-output validator for source
wrapper leakage and unsupported numeric claims. The validator must not be
implemented or evaluated against the v5 cases.

## Holdout readiness audit

The frozen M8 evaluation catalog contains 10 indexed source documents. Every
one is already named in prior M8 evidence, including the Python license page
that initially appeared unused. The full Pride and Prejudice source is too large
to index and is marked `size_skipped`; its four indexed sections are also all
referenced in prior evidence. The remaining local medical PDF is not present in
the frozen evaluation catalog and was previously used in M8 content-audit
evidence. There is no source in the current catalog suitable for a fresh v6
holdout.

| Indexed source family | Prior exposure |
| --- | --- |
| Pride and Prejudice sections 0–3 | All sections referenced in prior M8 evidence |
| Python 3.12 data, flow, license, and path docs | All referenced in prior M8 evidence |
| Python 3.13 path docs | Referenced in prior M8 evidence |
| FEMA emergency supply list | Referenced in prior M8 evidence |

The audit used catalog `runtime/m8-evaluation-ncfs4ist/index/catalog.sqlite`
(SHA-256 `986b5fe0af56fe72a6f9c61fd941b8cd66c507ce2e22bf9cc292ea0b864ea064`)
and checked all JSON files under `docs/evidence/m8/` for each indexed path.

## Follow-up completed

The local [Command Line Tools setup guide](COMMAND_LINE_TOOLS.md) was designated
outside the existing indexed corpus. Eight positive anchors and four controls
were checked against prior holdouts, then used in an isolated local catalog.
The evaluation ran twice; see [v6 results](M8_ANSWER_VALIDATOR_V6_RESULTS.md).
One question changed after the prototype was implemented but before any
retrieval or model probe, so v6 is diagnostic and cannot support promotion.
The validator and weighted-RRF candidate remain out of production.

The initial readiness audit led to the v6 source designation and evaluation.
The v5 weighted-RRF candidate remains rejected and unintegrated.
