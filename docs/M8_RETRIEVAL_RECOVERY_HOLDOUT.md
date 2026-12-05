# M8 retrieval recovery holdout

Frozen before the retrieval change was reapplied, before retrieval evaluation,
and before model calls. SHA-256:
`4e106b07f564a28efd6bd47a0b645d537e3329c4a78a307dbb456a3bb4435da0`.
The set contains eight answerable cases and four unsupported-detail controls.
References are assistant-authored; human review is pending. It is fresh
regression evidence, not a blind benchmark.

The source files are already staged in the private M8 evaluation workspace.
Their byte hashes were checked against the existing working-set manifest, and
each positive anchor was confirmed in the indexed source text. No retrieval
probing, model calls, source edits, downloads or index edits were used to prepare
the set. See the machine-readable [question and source record](evidence/m8/retrieval-recovery-holdout.json).

Score all eight positive cases by source ID and complete expected-passage
anchor. Review the four unsupported-detail controls separately for claims
invented from partial or unrelated context. Keep retrieval metrics distinct
from answer correctness and refusal quality. The pre-change `scripts/ai.py`
snapshot hash is `b43cfd9dae3eefe6a9efa7699f07f4d9b27db5a78d6281d8383195730b25be07`.
