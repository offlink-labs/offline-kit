# M8 tokenwise phrase fusion v5 results

The two repeats on the frozen v5 holdout each returned **8/8 fused exact
supports**, with **0/4 unsupported controls classified as supported**. The
gate defined in the [plan](M8_TOKENWISE_PHRASE_FUSION_PLAN.md) passed on this
holdout.

| Lane | Run 1 | Run 2 |
|---|---:|---:|
| Strict FTS | 4/8 | 4/8 |
| Tokenwise BM25 | 8/8 | 8/8 |
| Phrase only | 8/8 | 8/8 |
| Vector only | 4/8 | 4/8 |
| Fused | 8/8 | 8/8 |
| Fused control false supports | 0/4 | 0/4 |

This result does not show an improvement from adding the phrase lane: both
tokenwise BM25 and phrase-only retrieval already score 8/8 on these cases.
The v5 positives were specifically required to have a matching adjacent
phrase in their anchor-containing chunks. Treat the result as a reproducible
diagnostic pass, not evidence to integrate another production retrieval lane.
The v5 holdout is exposed and must not be reused to tune another candidate.

The run used the verified `all-minilm:l6-v2` model in an isolated Ollama
server at `127.0.0.1:11435` with cloud disabled. The existing listener at
`127.0.0.1:11434` remained untouched. Each run embedded 1,720 chunks, made 39
local model calls, and generated no answers. The server was stopped afterward.
Private reports remain in ignored local runtime storage; hashes are recorded
in the result manifest.

After the user accepted all 12 targets, two additional repeats were run using
the frozen method. Both again scored 8/8 for tokenwise BM25, phrase-only, and
fusion; vector-only and strict FTS scored 4/8, with zero unsupported false
supports. Each run embedded 1,720 chunks and made 39 local model calls. Their
private paths and hashes are recorded as user-approved repeats in the result
manifest. No answers were generated; the temporary service was stopped after
the runs.

This is development-machine retrieval evidence only. It does not establish
answer quality or close the M1 trial.

## User target acceptance

The user accepted all 12 frozen v5 targets. After that acceptance, both
existing private run reports were checked against the frozen holdout hash,
catalog hash, and committed result-manifest hashes; both matched. See the
[acceptance record](evidence/m8/tokenwise-phrase-fusion-v5-user-acceptance.json).
