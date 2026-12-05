# Synthetic content catalog fixtures

These files contain invented documents, URLs, sizes, digests, and rights-review
statements for local tests only. They do not authorize downloads or publication.

- `legacy-v1.json`: fractional MB conversion and original profile-compatible ID.
- `legacy-v2.json`: source dates, publisher digest, notice, flags, version/edition,
  manual pack, and placeholder folders that migration must preserve.
- `migrated-v3.json`: deterministic expected conversion of `legacy-v2.json`.
- `multi-document-v3.json`: two packs sharing documents, alternative TXT/PDF
  representations, and two document members of one ZIP. Its publication status
  exercises validation rules; it is not a signed or real published catalog.
