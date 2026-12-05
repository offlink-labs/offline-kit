# M8 answer-quality v21 plan

Status: complete. The accepted holdout was evaluated in exactly two authorized
local repeats. The candidate failed and is rejected for integration; the
exposed holdout is retired from tuning. See [results](M8_ANSWER_QUALITY_V21_RESULTS.md).

## Why v21

The v20 NASA experiment completed two authorized local repeats and scored 4/8
and 5/8 supported positives, below its 7/8 gate; it also regressed against
strict FTS on positive cases. V20 is rejected for integration, and its exposed
targets are retired from tuning. Follow-up review of NASA's current
[Super Intelligence guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/)
also found that generated answers may not be attributed directly to NASA,
which does not fit this product's source citations. V20's recorded results are
preserved; this source incompatibility is an additional reason not to promote
its fixture into the product corpus.

V21 uses a different source and entirely new target questions. The held
candidate is the current evaluation-only comma-boundary implementation at
`60af6fd44fba51e4fdea2a6c70620aa9b47995ea79637fd65928784cb74a6374`; no
candidate or production change was made for this packet. It proposes eight
supported targets (including four comma-delimited fronted time scopes) and
four unsupported quantity controls.

## Source and holdout

The source is the USGS 1976 booklet [Steps to the Moon](https://pubs.usgs.gov/gip/70039210/report.pdf).
USGS says most USGS information is public domain and requests credit to the
Survey as source. Only 2,274 bytes of selected prose were transcribed; images,
photographs, and captions were excluded. This is a historical text fixture,
not current lunar data. See the [selected text](evidence/m8/steps-to-the-moon-v21.txt),
[provenance](evidence/m8/steps-to-the-moon-v21-provenance.json),
[machine-readable holdout](evidence/m8/answer-quality-v21-holdout.json), and
[source and novelty audit](evidence/m8/answer-quality-v21-source-check.json).

The holdout SHA-256 is
`76145d8b505bf64749979bf021b96b40e1ea3b89facfe3dbeda3b64a9cabdc0e`.
The user accepted the exact holdout hash and explicitly authorized two
repeats. The acceptance predates catalog creation; see the
[acceptance](evidence/m8/answer-quality-v21-user-acceptance.json) and
[catalog preflight](evidence/m8/answer-quality-v21-catalog.json).

## Review gate

The two authorized repeats and answer review are complete. The separate
seven-day target-M1 trial remains open.
