# M8 branch coordination and delivery

Reviewed 2026-11-14. Repository visibility verified private.

| Existing work | Reuse / integration decision |
| --- | --- |
| `codex/m8-content-quality`, `63b5511` | Contains both 19/19 lexical retrieval and the prior synthesis fixes/comparison. Use this as the delivery branch; do not recreate that comparison. |
| `origin/main`, `394c675`, PR #28 | Mobile/PWA planning and schema are already merged. Integrated with merge `b298f49`; one README conflict resolved by preserving current M8 status plus the mobile section. No mobile implementation is duplicated. |
| `unified-product-parity` worktree | Observed clean and detached at `394c675`. Leave its checkout untouched; no unpublished changes were available to integrate at review time. |
| `codex/m5-offline-acceptance` worktree | Historical M5 acceptance branch. Leave its checkout untouched; M8 does not repeat M5/M7 hardware acceptance. |
| Open private PRs | None at initial review. Create one M8 implementation/evidence PR after integrating the current baseline. |

The current synthesis baseline has already tested gemma3:1b and the staged
qwen2.5-coder:3b with several prompts. Reuse [those findings](M8_SYNTHESIS_ROUND.md).
The [new candidate plan](M8_NEXT_CANDIDATE.md) changes only the evaluation model;
production settings stay fixed. Existing question fixtures, evaluator, M1
measurement helper and daily trial recorder are reused rather than duplicated.

CI integration and candidate evaluation can run independently. A candidate must
pass source-aware answer review before M1 promotion/performance acceptance.
Seven actual M1 dates, human source review and hardware observations remain
external acceptance gates; they cannot be fabricated on the development Mac.
