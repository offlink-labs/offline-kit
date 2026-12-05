# M3 acceptance evidence — Kiwix and curated reference packs

Recorded: 2026-11-11

## Pinned offline reference smoke test

- Selected source: `wiktionary-en-simple-nopic-2026-10`.
- Exact edition: `2026-10`.
- Local archive: `knowledge/kiwix/wiktionary_en-simple_all_nopic_2026-10.zim`.
- Observed local footprint: 31.4 MB, within the manifest's 50 MB cap.
- Reader: Kiwix 3.18.0 installed in `/Applications/Kiwix.app`.
- Offline result: the local archive opened in Kiwix and a search for `apple`
  returned native offline dictionary results while disconnected.
- Repeat behavior: downloader tests prove an existing ZIM emits `KEEP` and does
  not open a network connection. The Kiwix transfer remains opt-in through
  `KIWIX_ENABLE=1`.

## Curated-pack controls

- Programming: official versioned Python documentation is an automated source;
  data-science candidates require a version-pinned official source review.
- Medical: automated content is WHO/ICRC only and its plan displays a 2018
  edition plus a clear current-guidance/emergency-care warning.
- Survival: the starter source is a Ready.gov/FEMA guide.
- Travel: official consular/emergency records require a source and verification
  date before import.
- Books: the automated sample is public domain; the backlog requires
  jurisdictional rights review for each title.
- Kiwix encyclopedia and travel candidates are manual selections until their
  exact edition, license, size cap, and source URL are reviewed.

## Reproduction commands

```bash
make content-manifest-validate
make content-plan PACK_OVERRIDE=wikipedia
make kiwix-status
make kiwix-open
python3 -m unittest discover -s tests -v
```

These commands do not download Kiwix content. A new download requires an
explicit reviewed plan plus `make content-install PACK_OVERRIDE=wikipedia
KIWIX_ENABLE=1`.
