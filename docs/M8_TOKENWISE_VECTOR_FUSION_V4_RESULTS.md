# M8 tokenwise vector fusion v4 results

**Rejected for broader use: fusion scored 7/8 in each of two repeats; the gate
is 8/8.** Strict FTS scored 3/8, tokenwise BM25 7/8, vector-only 5/8, and
fusion 7/8. The miss in all three candidate lanes was M8-VF4-03, asking which
local maps the emergency supply list includes. The selected top-four passages
did not contain the reviewed anchor. All four unsupported controls retrieved
related sources, but none was classified as supported.

The two runs were identical. They embedded the 1,720 catalog chunks and 12
questions through the verified local `all-minilm:l6-v2` model on an isolated
Ollama 0.40.15 endpoint at `127.0.0.1:11435`, with cloud disabled. No answers
were generated. The temporary service was stopped. Port 11434, production
retrieval code, and runtime configuration were not changed.

This fails the cross-document holdout gate and rejects the candidate for
integration. Do not tune against this exposed set. The M8 broad retrieval gate
and M1 trial remain open. Full reports remain in private runtime storage; the
[aggregate evidence](evidence/m8/tokenwise-vector-fusion-v4-results.json)
contains case-level flags and report hashes without raw passages.
