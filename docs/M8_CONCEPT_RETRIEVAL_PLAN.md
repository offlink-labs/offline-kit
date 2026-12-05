# M8 concept retrieval experiment

Status: user approved dictionary download/testing; implementation and validation
completed. See [results](M8_CONCEPT_RETRIEVAL.md): 19/19 supporting-context checks
in two final runs, with all five intended refusals preserved. Runtime settings
and frozen cases are unchanged. This document retains the acquisition plan.

## Proposed resource

- Princeton WordNet 3.0 database-only archive:
  `https://wordnetcode.princeton.edu/3.0/WNdb-3.0.tar.gz`.
- Hard transfer cap: 20,000,000 bytes. Hard extracted-data cap: 64,000,000 bytes.
- Store archive and exact SHA-256 locally under ignored `runtime/` on the SSD.
  Read only allowlisted ordinary dictionary members; reject links, traversal,
  duplicate members and excessive size. Do not execute bundled code.
- Preserve the upstream license and provenance. A local hash checks downloaded
  identity; do not call it a publisher-authenticated checksum without one.
- No model downloads, host installs, runtime tuning or semantic-index enablement.

WordNet supplies independently authored synonym sets and lexical relationships;
see its [database format](https://wordnet.princeton.edu/documentation/wndb5wn)
and [license](https://wordnet.princeton.edu/license-and-commercial-use).
The experiment must establish whether a bounded lexical relationship actually
supports the remaining query; acquiring the resource does not guarantee 19/19.

## Implementation and validation

1. Parse data with standard-library code and synthetic lexicon fixtures first.
   Preserve query constraints; unknown words and negations cannot be discarded.
2. Use lexical evidence only for bounded candidate matching. The source passage
   remains the cited evidence. Do not treat the dictionary as answer evidence or
   use a model's self-approval as a validity gate.
3. Test unrelated paraphrases and negative controls prepared before evaluation.
   Include wrong-subject, unknown qualifier, negation, stale source, and
   cross-page combinations. Require the complete original passage and page.
4. Run the unchanged 24-case set twice; retain all five refusal expectations.
   Report retrieval separately from synthesis and do not tune on holdout outcomes.
5. Run regression/required checks and save hashes, limitations, license and
   provisioning implications. Missing or unsafe dictionary data must fall back
   to the existing literal path. Only adopt the approach if it passes controls.

The existing model, context/output limits, idle behavior and retention are fixed.
No M1 performance or acceptance claim follows from development-M5 testing.
