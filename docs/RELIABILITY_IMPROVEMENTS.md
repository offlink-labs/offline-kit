# Reliability improvements from the codebase review

This review covers the tracked checkout on 2026-11-11. The existing 75 tests passed before the fixes. Temporary, synthetic fixtures reproduced the issues below. No live source, model, or hardware acceptance is implied.

| Area | Observed failure | Implemented solution | Regression evidence |
| --- | --- | --- | --- |
| Download staging | A planted `.part` symlink could write outside the destination. | Reject a staged symlink and open staging/state files with `O_NOFOLLOW`. | `test_staging_symlink_cannot_write_outside_destination` |
| HTTP resume | A partial `206` range could be marked verified before the declared total was received. | Validate start, end, total, received bytes, and completed final length. | `test_incomplete_range_never_replaces_destination` |
| Download freshness | Repeated skips advanced `checked_at` without contacting the source. | Keep the last actual upstream check time on a local skip. | `test_skipping_existing_file_does_not_reset_upstream_check_time` |
| ZIP indexing | Secret filenames and generated directories inside an archive bypassed ordinary exclusions. | Apply the same exclusions to archive members. | `test_zip_secret_names_and_dependency_directories_are_excluded` |
| Duplicate catalog rows | Removing the canonical copy left a surviving duplicate hidden from search. | Reassign each surviving hash/source group inside the scan transaction. | `test_surviving_duplicate_remains_searchable_after_canonical_delete` |
| Grounded answers | An answer could receive the beginning of a document and a page-1 citation despite a page-9 match. | Select a bounded excerpt around a query match and cite its governing page marker. | `test_ask_cites_the_page_containing_the_matched_excerpt` |
| Semantic index | Search could return deleted catalog content. | Bind the derived index to a catalog fingerprint; require rebuild after changes. | `test_semantic_search_rejects_deleted_catalog_content` |
| Source dates | Catalog indexing time was used as a proxy for source verification. | Store optional publication and verification dates separately; reject a source whose known verification date is older than the configured RAG limit and label unknown dates in citations. | `test_source_dates_require_timezone`, `test_source_verification_date_controls_rag_freshness` |
| Semantic build memory | Chunk limits were checked only after collecting the entire corpus; all embeddings were encoded at once. | Iterate catalog rows, enforce the chunk limit as entries arrive, and encode in batches of 64 with an incremental vector budget. | Existing semantic fixture plus the new regression suite |

## Current follow-up after M7 (2026-11-14)

- **Source freshness:** Optional `published_at` and `verified_at` fields are available in the v2 manifest, but existing sources do not yet have independently reviewed verification dates. Add those only after source-specific checks. Establish separate expiry rules for medical and travel guidance before describing unknown-date material as current.
- **AI evaluation:** The original 20-case fixture still measures retrieval against a small synthetic document. A separate CC0 synthetic five-document, eight-case fixture now checks conflicting editions, later-page citations, stale sources, unsupported questions, and terms split across pages. It verifies retrieval paths, citation pages, source versions, and whether the model is invoked; it cannot establish factual accuracy of actual Ollama output. Add reviewed real-world licensed documents and run answer-quality checks on the intended M1 hardware before declaring M5 answer quality validated.
- **Memory on 8 GB M1:** [M7 measurements](M7_M1_ACCEPTANCE.md#quantitative-m1-review--2026-11-14) captured the small synthetic workload. Warning pressure and 629.13 MiB swap growth are retained; the user deferred runtime tuning. M8 will observe larger real-content use before proposing changes. Optional vector-index scaling remains unvalidated.
- **Release safety:** The earlier M6 prerequisite is complete. Pinned offline builds, verified backup/restore, mount-loss safeguards, reviewed write actions and target-M1 checks are recorded in [M7 acceptance](M7_M1_ACCEPTANCE.md), [release hardening](M7_RELEASE_HARDENING.md) and [v1.3.0](releases/v1.3.0.md).
- **Status language:** `AGENTS.md` and the implementation plan now distinguish historical fixtures, target reports and measured acceptance. M8’s [content and answer-quality work](M8_PLAN.md) remains planned.

The fixes preserve the CLI and require no manual data migration or network access. SQLite adds the optional source-date columns automatically on the next indexing run. Existing semantic indexes require an explicit rebuild because the new fingerprinted format rejects older derived indexes. Source files and downloaded assets are unaffected.
