# Integrated Library, Music, Search and content-pack review

Prepared on 2026-11-25 for the private current repository. The SSD source branch
and current GitHub repository have unrelated histories. This review branch is
based on the current repository's `main` and carries the combined source changes
without importing the archived commit history. The original source branch and
its neutral local commits remain intact.

## Included work

- Music browsing, personal collections, playback and native handoffs; see
  [Music milestones](../music/MILESTONES.md).
- Unified Search, Library presentation, category icons and internal scrolling,
  shared empty-category tables, and a full-width web-search action.
- Content catalog phases 1–4: versioned multi-document metadata, immutable plans
  and receipts, Library indexing recovery, and receipt-backed AI citations.
  See the [catalog plan](../knowledge/versioned-content-catalog-plan.md).
- Existing Maps/viewer and reader integration from the combined local work.

The review retains main's standalone phone prototype, clean-baseline records,
source-only rollback fixture, reader documentation, hidden-internal-file filtering,
and legacy `media/` indexing and VLC handoffs. CLI and package storage imports
now share the same guard and exception identities. Main-only regression cases
remain in the combined suite.

## Validation boundary

Validation uses an isolated review checkout, temporary workspaces and synthetic
content. Browser fixtures block external traffic or mock APIs. No real pack
downloads, live index changes, model provisioning, host-app installation or live
UI deployment were performed while preparing this review. The prior SSD phase-4
deployment is documented separately in [AI provenance](../knowledge/content-ai-provenance.md);
it does not establish deployment of the additional reconciliation fixes here.

The target-M1 physical recovery, memory and real-answer quality limitations remain
as documented. No new hardware acceptance or broad citation-accuracy claim is made.

## Recorded checks

- `PYTHONPATH=<existing SSD PDF adapter> python3 -m unittest discover -s tests -v`:
  **863 tests passed**, no skips. Test content and transfer servers were synthetic.
- `bash -n bootstrap.sh`, `make plan`, and
  `make content-plan PROFILE=starter`: passed without downloads.
- `make product-contract-check`: **72 conformance vectors passed**.
- `node --experimental-strip-types --test frontend/tests/*.test.mjs`:
  **15 tests passed**.
- The verified offline `scripts/build_ui.py` driver passed TypeScript and
  production bundling using existing staged npm/cache inputs. Final proof:
  `/private/tmp/combined-publish-build-proof-final/result.json`. Existing
  large-chunk build advisories remain.
- Nine browser suites passed: receipt citations, download categories, installed
  packs, category visibility, empty base categories, map source files, Music
  views, Music transport, and unified Search. They cover actual synthetic audio
  progression, seeking, paused restoration, Chat/Search/Reader/Maps continuity,
  filtering, narrow layouts, and no browser runtime errors.

The final source-file browser check also verifies that category buttons use two
columns and scroll inside the constrained panel without horizontal page overflow.
The obsolete fixture expectations for grouped Search rows and inline Music were
updated to match the documented separate-file Search and dedicated Music views.
