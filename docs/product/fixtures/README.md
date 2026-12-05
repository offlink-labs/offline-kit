# Synthetic parity fixtures

These tiny fixtures are planning/test inputs, not device-validation evidence. All text is authored for this repository and follows its existing software/test-fixture license. No user data, downloaded content or publisher-authentication claims are included.

`alpha/` and `beta/` are independent export roots, each with a catalog conforming to the proposed mobile schema. They deliberately reuse notes.txt and equivalent normalized titles. Alpha also includes a Unicode title to exercise default case folding. Copy each root as a unit; do not merge their files by basename.

[metadata-cases.json](metadata-cases.json) records expected ordered `(library_id, item_id)` pairs for the common metadata mode defined in C-02. These expectations are not observed runtime results. UPI-01 uses them for both adapters and expands them with pagination, invalid catalogs, versioning, filter rejection and resource-boundary cases.

Catalog size/hash values describe the exact supplied UTF-8 files. Source_kind is personal; missing publication/source-review dates are intentionally unknown. Integrity timestamps are synthetic fixture metadata. Publisher verification is false. Schema/hash/pack-reference validation of these fixtures is a planning-package check, not an authenticity or hardware check.
