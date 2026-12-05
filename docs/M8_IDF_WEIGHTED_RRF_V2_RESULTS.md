# M8 IDF-weighted RRF v2 cross-document results

Both repeats scored **8/8** exact supports with zero control false supports.
Equal-weight tokenwise RRF scored 7/8 and strict FTS scored 1/8 in each run.
The per-case weighted decisions matched exactly.

The fresh holdout spans *Pride and Prejudice* and the FEMA emergency-supply
checklist. Along with the earlier Python documentation holdout, this is
promising retrieval-only evidence on two source-reviewed sets. Neither set
measured generated answers; assistant reference review is not independent human
review. The candidate is still not integrated, and M8 remains open.

The machine-readable [run record](evidence/m8/idf-weighted-rrf-v2-results.json)
contains the raw-report hashes and private report locations. See the [holdout](M8_IDF_WEIGHTED_RRF_V2_HOLDOUT.md) and [fixed protocol](M8_IDF_WEIGHTED_RRF_V1_PLAN.md).
