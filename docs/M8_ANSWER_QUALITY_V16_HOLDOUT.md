# M8 answer-quality v16 holdout

Frozen on 2026-11-18 before catalog creation, retrieval probes, or model
inference. This set follows v15's land/ocean wrong-subject answer with a new
source: a fixed browser-rendered snapshot of the National Weather Service
Atlanta heat-products page. It tests whether the candidate keeps warning type,
requested relation, lead time, threshold, confidence, and duration attached to
the correct statement. See the [machine-readable targets](evidence/m8/answer-quality-v16-holdout.json),
[source fixture](evidence/m8/nws-atlanta-heat-v16.txt), [provenance](evidence/m8/nws-atlanta-heat-v16-provenance.json),
and [source/novelty check](evidence/m8/answer-quality-v16-source-check.json).

- Holdout SHA-256: `d94c7c6ec0b34c5b85a2ea31377d39a17585280c8147a15b148e17c61f66213a`
- Source snapshot SHA-256: `347ed614ee222de714e6f58805f3b5ad278761a645b4be472c633e37d1780034`
- Candidate logic SHA-256 before the mechanical holdout allowlist insertion:
  `1551ca5c31cdbccc49d35a2c8e23e227dea94fd56566be7242d6f32c8b357e97`
- Eight supported positives and four unsupported numeric controls.
- Exact question duplicate check across earlier M8 answer-quality holdouts: 0.

The positives ask about each product's advance notice, confidence, heat-index
trigger, and maximum-temperature trigger. The controls use related values with
a different relation: a trigger is not a ceiling, advance notice is not product
duration, and forecast confidence is not the share of temperatures meeting a
criterion.

The NWS page is public-domain government information unless otherwise noted;
third-party content is excluded. This snapshot contains selected page text only,
not raw HTML. Its hash covers the local snapshot, not the upstream response. It
is a fixed evaluation reference, not current operational weather guidance.

**Review gate:** accept this exact holdout hash before any catalog or retrieval
or model probe. After acceptance, pin the final candidate and evaluator hashes
and get authorization for the exact inference scope. The proposed comparison is
two local strict-FTS versus weighted-RRF repeats with paired output validation.
Each repeat must clear the 7/8 positive gate and decline all four controls; any
number assigned to the wrong relation fails the control gate. The shared
volume-level attempt ledger permits at most two invocations and consumes a slot
even if an invocation fails. Do not tune against exposed v15.
