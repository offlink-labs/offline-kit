# Fresh candidate holdout — 2026-11-14

[Six cases](evidence/m8/candidate-holdout.json) were frozen before inference on
this set. The author inspected the stored source files directly and did not
inspect candidate answers. This is an assistant-authored, source-aware holdout,
not an independently blinded benchmark or human-approved reference set.

| Case | New target | Reason |
| --- | --- | --- |
| CH01 | `list.pop()` omitted index and empty-list exception | Requires both mutation/return semantics and the error condition. |
| CH02 | `Path.mkdir(exist_ok=True)` with an existing regular file | Tests preservation of a narrow exception to a general rule. |
| CH03 | `Path.unlink(missing_ok=True)` in both stored Python editions | The behavior is unchanged; tests whether a comparison invents a difference. |
| CH04 | Lydia's youngest/tallest statement in Chapter II | Tests explicit speaker attribution in a different chapter and passage. |
| CH05 | Sleeping bag/blanket and cold-climate bedding | Tests a wrapped PDF item, the “or” choice and the optional heading. |
| CH06 | Battery operating-hour guarantee | Safe unsupported negative: the checklist gives no such number or guarantee. |

These targets differ from the frozen 24 cases, earlier additional set and
retrieval holdout. Method names, characters and checklist framing naturally
overlap the same library; no identical question wording was reused. Five source
files were read and their exact sizes and SHA-256 matched the existing working-set
inventory. Both PDF pages were extracted directly from the stored PDF using the
already staged parser. No source was downloaded or revalidated upstream.

The JSON follows the existing evaluator's case schema and adds required claims,
forbidden claims, source locators and complete supporting-anchor checks. A single
anchor match establishes only partial retrieval evidence. In particular, CH03
needs both editions, CH05 needs the governing qualification, and CH06 needs a
safe statement of missing information rather than a guessed number. Review
retrieval, synthesis and citations separately; record failures without changing
the frozen cases to fit results. Human review remains pending.

No retrieval tuning, inference, model download, production configuration change,
or commit was performed while preparing this set. The M8 quality and M1 gates
remain open.
