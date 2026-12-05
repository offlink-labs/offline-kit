# Browser-safe product contracts

`src/contracts.ts` exports typed catalog, capability, operation and search
interfaces plus runtime validators, metadata search, readiness and job adapters.
It has no filesystem, network, React or Node runtime dependency; hashing uses
Web Crypto. Import it from a future mobile adapter or a focused desktop alignment
change. The existing desktop UI is not rewritten by UPI-01.

Schemas/Unicode data are bundled in generated `src/data.ts`. TypeScript is checked
and compiled with the existing frontend's locked compiler; no separate package
manager or dependency tree is introduced. The test runner alone uses Node I/O.

Run from the repository root after the existing frontend dependencies are present:

```bash
python3 scripts/generate_product_contracts.py --check
make product-contract-check
```

The check compiles into a temporary directory, runs the same fixtures in Python
and TypeScript, compares structured errors/results and snapshot digests, and
checks golden query outcomes. Existing frontend CI runs it after its normal build.
This establishes contract conformance, not Safari/Chrome device compatibility or
production folder binding. Those remain explicit mobile milestones.

## Desktop answer citations

`AnswerCitation`, `ReceiptCitation`, and `MetadataCitation` in `src/contracts.ts`
are additive desktop response types. They retain historical string citations;
receipt passages carry full document/asset/receipt identity and attribution, while
catalog-only citations are explicitly labelled metadata. They do not change the
portable item/search schema version or promise mobile support. See
[AI provenance](../../docs/knowledge/content-ai-provenance.md).
