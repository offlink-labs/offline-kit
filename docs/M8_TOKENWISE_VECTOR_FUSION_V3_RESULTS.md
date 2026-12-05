# M8 tokenwise vector fusion v3 results

**Pass on this holdout: 8/8 exact supports in each of two repeats, with zero
unsupported false supports.** The strict FTS baseline scored 2/8. Tokenwise
BM25 scored 8/8, vector-only scored 8/8, and their RRF fusion scored 8/8.
All four unsupported controls retrieved related sources, but none was
classified as exact support.

Both repeats were identical. They embedded the 1,720 catalog chunks and the
12 queries through the verified local `all-minilm:l6-v2` model on an isolated
Ollama 0.40.15 service bound to `127.0.0.1:11435`, with cloud disabled. No
answers were generated. The temporary service was stopped; the existing
service on port 11434 and production retrieval configuration were untouched.
Raw reports remain in private runtime storage; aggregate results and hashes
are in the [machine-readable record](evidence/m8/tokenwise-vector-fusion-v3-results.json).

This supports the candidate on one fresh, query-overlap-validated holdout. It
does not justify production integration, establish generated-answer quality,
or close the M1 trial. Before integration, run a broader independent holdout
across varied sources and document types. Do not tune on this exposed set.

## User-approved confirmation repeat — 2026-11-15

After the user accepted all 12 frozen v3 targets, two additional retrieval-only
repeats reproduced the result: fused retrieval scored **8/8** on each run, with
zero unsupported false supports. Strict FTS scored 2/8; lexical BM25 and
vector-only each scored 8/8. No answers were generated. The temporary,
cloud-disabled Ollama service used the already-staged `all-minilm:l6-v2` model
on `127.0.0.1:11435` and was stopped afterward; the existing 11434 listener was
unchanged. Report hashes and private runtime paths are in the
[user-accepted repeat evidence](evidence/m8/tokenwise-vector-fusion-v3-user-acceptance.json).
