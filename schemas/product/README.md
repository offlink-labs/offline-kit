# Product contracts v1

These JSON Schemas and Python/TypeScript adapters establish C-01–04 and C-07
for UPI-01. The mobile v1 export proposal remains readable; the product profile
adds bounds and optional categories/notice fields. Existing desktop API/SQLite
formats are mapped, not replaced. See [UPI-01 implementation](../../docs/product/UPI_01.md).

## Pinned profile and validation

- 8 MiB maximum serialized input; nesting depth 24; 10,000 items and 1,000 packs
  per catalog; 100 libraries per search; page size 1–100. Each complete catalog
  collection and capability collection is bounded at 8 MiB, not just each member.
  JSON numbers must be finite and within JavaScript's safe range.
- Paths are relative POSIX paths. Dot/empty segments, controls, backslashes,
  colons and percent escapes are rejected conservatively, even if a real file
  contains those characters. Filesystem checks additionally reject symlinks.
- Date-times use a strict RFC3339 profile: uppercase T/Z or explicit timezone,
  years 0001–9999, up to six fractional digits, actual calendar dates, no leap
  seconds. Unknown dates are omitted.
- Source URIs use an absolute ASCII URI profile with valid percent escapes.
  HTTP(S) requires a nonempty ASCII hostname, optional numeric port ≤65535, and
  no credentials. International domains must use ASCII encoding; IPv6 literals
  are outside this initial source profile. No URI is fetched during validation.
- Unknown additive catalog properties are tolerated within global size/depth
  bounds. Requests/capabilities/operations/identity records reject unknown fields.
  Invalid catalogs fail as a unit; records are never silently dropped on import.
- Trusted bundled schemas use a deliberately small supported subset of Draft
  2020-12. The generator rejects unsupported keywords/formats. The adapters are
  not general-purpose schema interpreters and cannot fetch external references.
  Date/URI format assertions and semantic reference/hash checks are mandatory.

## Unicode and provenance

Metadata mode pins **Unicode 13.0.0** NFKC followed by default case folding.
The assignment ranges and case-fold mapping were generated locally with Apple's
CPython 3.9.6 (`unicodedata.unidata_version == '13.0.0'`) using
`scripts/generate_product_unicode.py`. No remote data, model or package was
installed. Python and modern JS native normalizers handle assigned sequences;
frozen assignment boundaries keep later-assigned scalars inert, so changing a
host Unicode version does not silently change the v1 search contract. Whitespace
is the Unicode 13 White_Space set; sorting compares Unicode scalar values.

The approach relies on [Unicode normalization stability](https://www.unicode.org/reports/tr15/#Versioning_and_Stability).
Adapters require native normalization support for Unicode 13 or newer. The
Python runtime baseline is 3.12+; browser hardware support is still MOB-01 work.
The [Unicode license](UNICODE-LICENSE.txt) was fetched from
https://www.unicode.org/license.txt on 2026-11-14; the generated database is a
transformation of Unicode data, not new original Unicode character definitions.
The source generator is original project code. Preserve this notice and the
license when distributing the generated TypeScript data.

`scripts/generate_product_contracts.py` bundles the schemas and Unicode table
into TypeScript without external packages. `--check` verifies drift. Both the
data and fixture SHA-256 pins are recorded in [pins.json](pins.json).
