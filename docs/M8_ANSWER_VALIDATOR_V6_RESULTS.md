# M8 answer-output validator v6 results

The v6 local set ran twice with `gemma3:1b` on the Apple M5 through a
temporary cloud-disabled server on `127.0.0.1:11436`. Each run generated 30
answers. The server was stopped afterward. No model weights were downloaded,
and production code, retrieval settings, and model settings were not changed.

The candidate failed the answer-quality gate. Applying the deterministic
validator to the exact same saved weighted-RRF answers left paired scores
unchanged at **4/8 and 3/8** correct-and-cited positives, with **4/4**
unsupported-detail controls declined on both repeats. Strict FTS scored **5/8**
and **6/8** positives and declined all four controls. Weighted RRF regressed on
positive answers that strict FTS answered correctly.

The validator rejected no weighted-RRF answers. There were no unsupported
numeric claims or source-wrapper leaks in those answers, so it did not improve
the score. The initial harness made an extra, separately sampled “validated”
generation; those stochastic outputs are diagnostic only and excluded from the
paired comparison.
It also did not prevent the model from confusing the meaning of READY, answering
a make-prompt question with an unrelated command, or returning only a filename
instead of the requested warning about the older installer image. Do not
integrate the validator or weighted-RRF retrieval candidate.

See the [frozen holdout](M8_ANSWER_VALIDATOR_V6_HOLDOUT.md),
[manual answer review](evidence/m8/answer-validator-v6-answer-review.json), and
[machine-readable results](evidence/m8/answer-validator-v6-results.json). One
question was revised after the evaluation prototype changed, but before any
retrieval or model probe. Treat this run as diagnostic, not as a
promotion-quality result. The user accepted the initial holdout at SHA-256
`48bd5d55…`, while the final file used in these runs was `bf2b83fe…`. Expected
claims and controls stayed the same, but the exact question set differed from
the accepted file. Do not rerun this exposed set. Future answer-validator work needs a fresh holdout
frozen before the evaluator changes. Raw reports remain in the ignored runtime
directory and are identified by hash in the results record. This run validates
the Apple M5 development host only, not target M1 performance.
