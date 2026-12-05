# M8 answer-quality follow-up v3

## Diagnosis and targeted change

The v2 weighted-RRF contexts contained relevant supporting evidence for the
three observed answer failures. The miss was at synthesis: the model promoted
an example output to a general answer, invented an unsupported number, and
copied a `SOURCE:` wrapper from the prompt into its response. The weighted lane
also regressed on `Path.read_text`, which strict FTS answered correctly. This
points to prompt-level evidence handling, not a reason to change retrieval.

The tested prompt candidate instructed the model to distinguish examples from
stated rules, avoid unsupported exact guarantees, explicitly decline when the
excerpt does not establish a requested detail, and leave citation labels and
metadata to the application. It was evaluated against the fresh
[v3 holdout](M8_ANSWER_QUALITY_IDF_RRF_V3_HOLDOUT.md), frozen before the
change. The candidate failed and the production prompt was restored unchanged.
The strict FTS lane remains the baseline; weighted RRF remains an
unintegrated candidate.

## Result

Both repeats failed. Weighted RRF scored 4/8 positives and 2/4 control declines;
strict FTS scored 0/8 positives, with control scores varying from 3/4 to 2/4.
The prompt change did not prevent example-value promotion, unsupported numeric
and ordering claims, source-wrapper leakage, or malformed/incomplete answers.
The candidate prompt was rejected and the production prompt restored unchanged.
Weighted RRF remains unintegrated. See the [results](M8_ANSWER_QUALITY_IDF_RRF_V3_RESULTS.md)
and [answer review](evidence/m8/answer-quality-idf-rrf-v3-answer-review.json).

Strict FTS retrieved none of the eight positive anchors, so the set did not
measure candidate positive no-regression. Do not tune further against this
exposed holdout.
