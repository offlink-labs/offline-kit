# M0 baseline audit (historical snapshot)

Status: M0 implementation evidence is maintained by the M0 test suite and PR. This document records the baseline at M0 completion; the former M1/M2 deferrals below are annotated with their current implementation status, not retained as a statement of present capability.

| Contract area | Current implementation | M0 coverage | Deferred work |
| --- | --- | --- | --- |
| Read-only planning | `bootstrap.sh`, `library.py`, and `content.py` have distinct plan paths | `content` and `library` tests assert that planning neither invokes the downloader nor creates library state | A process-level network isolation test for every command |
| Download destination safety | `library.py:path_of` restricts asset roots, requires the expected mounted SSD, and rejects symlinked ancestors | Unsafe absolute/traversal/category paths, unexpected mount, and symlink parent tests | Manifest v2 is implemented; device-identity checks remain future hardening |
| Content budget and profiles | `content.py` calculates a conservative configured maximum before dispatch; `library.py` enforces per-file free-space and byte caps | Budget, low-space, interrupted transfer, invalid range fallback, changed ETag response, and hash-mismatched corrupt payload fixtures | M1 downloader/state behavior is implemented; live-source and hardware validation remain outstanding |
| Indexing | `index.py` uses SQLite FTS5 and skips symlinks, known secret filenames, and generated directories | Temporary-root add/update/delete and secret/symlink exclusion tests | M2 adds provenance, hashes, moves, deduplication, HTML/PDF/ZIP adapters, and transactional scans; recovery and broader adapter work remain future hardening |
| Git repositories | `repos.py` requires registered GitHub URLs and clean fast-forward updates | Symlinked repository target and dirty-checkout no-pull tests | Diverged and live remote lifecycle fixtures |
| Reproducibility | Repository had a test command but no Make entry point | `make test` and `make lint` are introduced | macOS/M1 and live-source validation require manual approval and hardware |

## Deployment-layout finding

The checkout currently lives at `/Volumes/OFFLINE-KIT/offline-kit`, while the
README describes a repository rooted directly at `/Volumes/OFFLINE-KIT`. The
tools are deliberately relative to their checkout, so M0 does not move or
restructure user files. Any mount identity policy must account for the approved
checkout layout and is deferred to M1 design work.

## M0 non-goals

M0 does not change the source manifest schema, perform content downloads,
install software, add external dependencies, or alter user content on the SSD.

## Deferred backlog

- Manifest schema v2, persistent per-asset state, conditional metadata semantics, and validated resume identity were delivered in M1. Trusted publisher checksums still depend on source-specific evidence.
- M2 now rejects corrupt or unsafe ZIP archives and safely indexes bounded ZIP text; PDFs are indexed when `pypdf` is available. Publisher authenticity remains independent of local integrity hashes.
- M2 now records source provenance, detects moves, deduplicates by content hash, extracts HTML/PDF/ZIP text, and uses transactional scans. Interrupted-job recovery and additional adapters remain future work.
- Mount validation currently protects content download operations. Apply a shared mount/device validator to every mutating script in M1.
- Live upstream URL/license verification is documented separately with its date and outcomes; it is not a substitute for pinned publisher checksums.

## Starter-source header check (2026-11-10)

This was a read-only HTTPS `HEAD` check of the precise starter file URLs and
their configured source pages. No payloads were downloaded.

| Asset | File/source-page reachability | Observed metadata | Audit outcome |
| --- | --- | --- | --- |
| Python 3.12 HTML docs | Both returned HTTPS 200 | ZIP: `application/zip`, 51,725,318 bytes, Range support, ETag and Last-Modified present | Updated manifest estimate to 52 MB and cap to 60 MB; the previous 40 MB cap would have rejected the valid current file. |
| WHO/ICRC Basic Emergency Care | Both returned HTTPS 200 | PDF: `application/pdf`, 4,257,550 bytes, Range support and Last-Modified present | Reachable within the existing 15 MB cap. |
| FEMA checklist | Both returned HTTPS 200 | PDF: `application/pdf`, 152,185 bytes, Range support, ETag and Last-Modified present | Reachable within the existing 10 MB cap. |
| Project Gutenberg text | Both returned HTTPS 200 | Plain text: 772,386 bytes, Range support and Last-Modified present | Reachable within the existing 5 MB cap. |

The HTTP headers establish reachability and basic transport metadata only; they
do **not** verify the license assertions or provide publisher SHA-256 values.
The manifest therefore continues to label local hashes as integrity checks, not
authenticity proofs. A manual license review and any publisher-signed checksum
collection remain ongoing source-onboarding work; they are not proven by the M0 header check.
