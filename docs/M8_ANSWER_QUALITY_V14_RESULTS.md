# M8 answer-quality v14 diagnostic results

Two private reports for the frozen NOAA v14 holdout appeared before any
exact-hash acceptance record. The isolated catalog was created at 07:58:06 EST;
the reports were recorded at 12:59:12Z and 12:59:22Z. The user later accepted v14 at 08:01:12 EST, after those artifacts were
created. These are pre-acceptance diagnostics, not authorized repeats. See the
[holdout](M8_ANSWER_QUALITY_V14_HOLDOUT.md), [plan](M8_ANSWER_QUALITY_V14_PLAN.md),
[machine-readable diagnostic](evidence/m8/answer-quality-v14-results.json), and
[manual review](evidence/m8/answer-quality-v14-answer-review.json).

| Lane | Diagnostic 1 correct and supported positives | Diagnostic 2 correct and supported positives | Numeric controls declined |
| --- | ---: | ---: | ---: |
| Strict FTS | 3/8 | 3/8 | Generic retrieval refusals on most controls; one unsafe answer in diagnostic 2 |
| IDF-weighted RRF | 5/8 | 5/8 | 4/4 each |
| IDF-weighted RRF with paired validation | 5/8 | 5/8 | 4/4 each |

Weighted RRF answered more supported positives than strict FTS, but missed the
7/8 threshold in both diagnostics. It confused the local-tsunami arrival time
with the distant Russia example, answered a natural-warning question with the
reason local tsunamis are dangerous, and substituted the interval between
crests for the duration of dangerous currents. Paired validation rejected
nothing; all three errors used plausible source quantities or adjacent source
claims, exposing the limits of numeric checks without semantic grounding.

The weighted lane declined all four unsupported numeric controls before model
generation. Each diagnostic generated 13 answers across both retrieval lanes.
The reports identify `gemma3:1b` at `127.0.0.1:11436`; their recorded fields do
not establish that Wi-Fi was disconnected. The source is selected
browser-rendered NOAA text, not original HTML, so HTML ingestion is untested.
No production retrieval, prompt, model, or configuration settings changed.
The candidate fails the 7/8 positive gate. Because the catalog and reports
predate exact-hash acceptance, v14 is exposed and cannot be rerun or used for
tuning. Any further evaluation requires a fresh holdout and an acceptance gate
that blocks execution before the acceptance record and post-acceptance catalog
exist. The separate seven-day target-M1 trial remains pending.
