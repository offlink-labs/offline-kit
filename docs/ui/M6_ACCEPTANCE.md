# M6 integration and remaining acceptance

**Status (2026-11-13):** Implementation, M6 acceptance validation and final local code review complete. This delivery closes M6 on merge. User visual approval and M1 normal-use, accessibility/privacy, real-service recovery and disposable failure checks have passed. The user confirmed all three remaining missing model/catalog/SSD-root scenarios passed on the M1, including restoration. See the [final target results](../TARGET_M1_ACCEPTANCE.md#final-m6-disposable-recovery-results--2026-11-13).

The tracked React UI now provides library search and previews, source metadata, pack review, explicit online download confirmation, local indexing, job polling/cancellation, local cited chat, conversation history, and memory settings/deletion. The FastAPI API uses one loopback origin, Host and Origin checks, a CSRF token for writes, and `no-store` responses. Pack downloads use the existing bounded downloader through a trusted local subprocess; indexing uses the existing scanner. Content actions use pack or catalog IDs. Settings accepts validated paths for the two registered local apps; no request accepts a shell command.

UI memory lives in `runtime/ui/state.sqlite` on the validated SSD root. It has a 90-day default, session-only mode when auto-save is off, scoped and global deletion, and startup/retention cleanup. Tests use a temporary SSD and verify source files survive deletion. The existing backup selection excludes `runtime/ui/`.

## Final review verification — 2026-11-13

See [the review report](M6_FINAL_REVIEW.md) for scope, fixes and exact checks.
All final checks passed. The user subsequently authorized commit and merge; this delivery closes M6 on merge.

## Design-completion verification — 2026-11-13

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`: **151 tests passed** (29.014 seconds). Existing resource/deprecation warnings remain. New runtime tests cover installed-model selection, persistence, override/reset/deletion behavior, same-origin CSRF and guarded app paths.
- `npm_config_offline=true npm run build --prefix frontend`: TypeScript and Vite production build passed using installed locked dependencies.
- `python3 tests/ui/check_all_tabs_browser.py`: passed against `tests/ui/all_tabs_fixture.py`. All six desktop views, 320–1536 px layouts, reduced-motion/forced-colors emulation and 2× CSS zoom reflow proxy passed. Functional checks cover model/app/name preferences, confirmed retention changes, saved/session-only chat, citations, scoped deletion/reset, download confirmation/cancel/retry/failure/completion and missing-service/read-error recovery. See the [exact report](evidence/m6-design-completion/browser-checks.json).
- `python3 tests/ui/check_home_browser.py` and `python3 tests/ui/check_catalog_browser.py`: passed against their disposable fixtures, including Home recents/auto-save, Search/Library filters, confirmed mocked handoffs and explicit intercepted Google navigation.
- No external browser requests, JavaScript errors or sensitive browser storage were observed. Runtime, settings and history responses use `no-store`. Fixtures use injected local models and jobs; no live download or app launch occurred.
- `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`, `make lint` and `git diff --check`: passed. Plans only inspect/report; no installer or content download ran.
- Screenshots and per-tab wireframe comparison are in [six-tab design evidence](evidence/m6-design-completion/README.md). The user subsequently approved the six-tab design after reviewing the wireframe comparisons and corrected Library alignment. Native VoiceOver, actual browser zoom and target-M1 failure checks were subsequently passed by user report; see the final target record.

Updated static bundle: **419,498 bytes**, SHA-256 `948f08413e27de5138c1709449a85ba9d3c9b3652a46a6b3f91d5b888bbe5916`. Packaged files exactly match `frontend/dist`; four bundled font files, three OFL notices and runtime notices were verified. The provisioning manifest records this local build.

## Historical verification

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`: 128 tests passed on 2026-11-12 after the accessibility, failure-state, and model-redirect fixes. The suite reported resource/deprecation warnings. A focused 18-test web/API run passed.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_web_memory -q`: 3 tests passed for same-origin enforcement, local chat persistence, session-only mode, retention validation, reset, deletion, source preservation, and model/storage health.
- `npm run build` in `frontend/`: TypeScript and Vite production build passed after the accessibility changes on 2026-11-12.
- `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`, `git diff --check`, and `make lint`: passed. The planning commands did not install or download content.
- Download/index API tests use injected runners and temporary drives. They cover unconfirmed indexing, authorized cancellation, failed jobs, missing model/app/catalog/SSD states, and preservation of a fixture source file. They do not download live content or mutate the real library.
- A production bundle served from a disposable fake SSD on `127.0.0.1:8017` supported keyboard search, item details/preview, and fixture chat. The accessibility tree exposed named controls/status; 320 px and 390 px layouts had no horizontal overflow. Observed JS, CSS, three font families, and API calls stayed on localhost. Sampled text contrast ratios: body 11.34, status 6.47, result secondary 4.76, button 7.39. The fixture server was stopped afterward.
- An earlier browser controller stalled on the native Reindex confirmation. A later local Playwright Chromium run dismissed that dialog and observed zero `/api/jobs/index` requests. The temporary-root API tests also cover confirmation and cancellation; no real index job ran.
- A disposable fixture on `127.0.0.1:8017` confirmed a saved fixture chat and its local citation in the production UI. Playwright inspected Local Storage, Session Storage, IndexedDB databases, and Cache Storage after the chat; all were empty. Every observed page request used the loopback origin, and `/api/conversations` returned `Cache-Control: no-store`. No real download ran.
- The accessibility review checked semantic controls and measured contrast in the fixture. Buttons and form controls have a 44 px minimum height. At 390 px, Chromium forced-colors and reduced-motion emulation showed no horizontal overflow; a captured rendering showed readable text, distinct borders, and a visible keyboard focus ring on the selected result. Both media queries were active and `:focus-visible` matched. This is an emulated visual check, not a native macOS settings or VoiceOver sign-off. The subsequent user-reported M1 checks passed VoiceOver and 200% browser zoom; see the target acceptance record.
- View changes now focus the new heading; search failures are alerts; the selected conversation is identified; failed settings and empty pack responses no longer appear to load indefinitely. A twofold CSS-zoom proxy at 780 px and 640 px showed no document overflow or clipped controls across all four views. Chromium did not change actual browser zoom when sent the keyboard shortcut, so the browser 200% gate remains manual.
- Health now reports actual free space and probes the configured model with a fixed loopback HTTP connection that cannot follow a redirect. A temporary-root test injects model availability and verifies the response; missing catalog still reports its own readiness state.
- The local Ollama generation request now rejects HTTP redirects, preventing a loopback model endpoint from causing any follow-on off-machine request. A regression test checks the default opener's redirect policy while preserving the existing injected-opener tests.
- Poppins, Lexend, and JetBrains Mono files and OFL notices are pinned and hashed in [font provenance](../../frontend/src/assets/fonts/README.md). The production bundle contains four local TTF files and three OFL notices. After the accessibility fixes, `python3 scripts/package_ui_bundle.py` produced a 401,832-byte archive with SHA-256 `60bca4e6e892091fa4e36e0fa1bfa81bc9047a455e06ed98d6dcacea059ec0a2`; the historical provisioning manifest recorded it.

## Post-redesign M1 report and startup fix — 2026-11-13

User-reported working tabs: Home, Search, Library, Download and general Settings.
Chat failed because the launcher could not discover an installed Ollama app;
the staged installer was still zipped. The user authorized an automated offline
setup flow. Bootstrap now offers a confirmed installation from the pinned ZIP,
verifies integrity and macOS app assessment, and starts the installed command
with the SSD model store. The UI still opens if setup is declined or fails.

Validation: **164 Python tests passed** (17.995 seconds). The real staged app
was installed into temporary Mac storage and tested with real `gemma3:1b`
inference through the production Chat API; readiness, a correct cited answer
(1.93 seconds), unsupported-content refusal, repeat startup and shutdown passed
on the **M5/macOS 26.4.1**. Existing installed apps and SSD models were retained.
See [setup and M1 retest instructions](../OLLAMA_OFFLINE_SETUP.md).

### M1 retest passed — 2026-11-13

The user subsequently confirmed automatic Ollama installation, runtime available
in Settings, and offline Chat with citations on the M1. **The M1 setup and cited
Chat gate is passed**, based on the user's target-hardware report. Together with
the preceding five-tab report, this establishes normal-use passes for all six
redesigned tabs. See the [recorded results](../TARGET_M1_ACCEPTANCE.md#post-redesign-m1-validation-passed--2026-11-13).

The subsequent user report passes native accessibility, Safari storage/network
checks, real-service refusal/stop/restart/reuse, canceled/failed fixture jobs and
the missing Kiwix app state. All four browser storage counts were zero; Chat and
conversations had `Cache-Control: no-store`. See the target record linked above.
The final M1 report also passes missing model/catalog/SSD-root scenarios and restoration; all M6 target validation checks are now recorded as passed.

## M6 delivery closure

All M6 implementation, visual and target-M1 validation gates are satisfied.
The [final local code review](M6_FINAL_REVIEW.md) fixed two findings and passed 181 Python tests, the offline build and four browser suites. This reviewed delivery closes M6 when merged. PR #22 was previously reported merged by the user.

## Recovery fixture implementation — 2026-11-13

`tests/ui/recovery_fixture.py` serves the production UI/API on loopback port 8022
against fresh temporary data. Terminal commands select missing model, catalog,
or root, restore the same data, and quit. No production failure-control endpoint
is added. Model listing is injected; catalog/root absence is a real rename inside
the owned temporary directory. Actual SSD/model/app files are not changed.
Verification on the development M5:

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`: **178 tests passed** in 26.066 seconds, including four new fixture tests covering failure responses, blocked writes, source/catalog/history preservation, restoration and cleanup. Existing dependency/resource warnings remain.
- `PYTHONDONTWRITEBYTECODE=1 python3 tests/ui/check_recovery_browser.py`: **passed** with Chromium 151.0.7922.34. All three missing-state and restoration flows passed through the fixture CLI and production UI; no external page requests or JavaScript errors. See [browser report](evidence/m6-recovery/browser-checks.json).
- `bash -n bootstrap.sh`, `make plan`, `make content-plan PROFILE=starter`, `make lint`, and `git diff --check`: passed. Planning did not download or install anything.
- The SSD Python runtime launched `tests/ui/recovery_fixture.py`, accepted all three missing-state commands and restoration, and quit with temporary-data cleanup. This used loopback port 8022 and synthetic data only.

The user subsequently confirmed all three scenarios and restoration passed on
the M1. This does not claim a physical unmount or replacement-disk recovery pass.

## UI design acceptance

**Approved — 2026-11-13.** After viewing all six implemented tabs alongside their wireframes, the user requested that the Library card grid and detail panel be top-aligned. That correction was implemented and shown in a production-browser screenshot. The user then said, “What's implement looks great! What's next?” and explicitly asked to save the review outcome. This records visual acceptance of the shared shell and all six tabs, including the alignment correction. It does not approve unperformed hardware/accessibility checks or authorize a push/merge.

Reviewed implementation: `5118d54` plus the Library alignment correction committed with this review record. The count/status row now precedes the Library's two-column region; card and detail tops match at 1536 and 1280 px. The build and 780/390/320 px reflow checks passed. The Library desktop capture was refreshed from the production build using disposable content.

The user designated these six wireframes as M6 acceptance targets on 2026-11-12. The images are design references with sample data, not implementation evidence. Acceptance follows the written design system, root specification, privacy contract, and accessibility requirements where generated image details differ.

| Target | Implementation and screenshot evidence | Visual review / user acceptance |
| --- | --- | --- |
| Home | D1/D2 implemented; [desktop/narrow screenshots and fixture checks](evidence/m6-home-sidebar/README.md) | Approved 2026-11-13 (sidebar/Home initially approved 2026-11-12); M1 normal use passed; accessibility/privacy and disposable recovery passed |
| Chat | Implemented; [screenshots and fixture checks](evidence/m6-design-completion/README.md) | Approved 2026-11-13; native M1 normal use passed; accessibility/privacy and disposable recovery passed |
| Search | D3 implemented; [screenshots and validation](evidence/m6-search-library/README.md) | Approved 2026-11-13; M1 normal use passed; accessibility/privacy and disposable recovery passed |
| Library | D4 implemented; [screenshots and validation](evidence/m6-search-library/README.md) | Approved 2026-11-13; M1 normal use passed; accessibility/privacy and disposable recovery passed |
| Download | Implemented; [screenshots and fixture checks](evidence/m6-design-completion/README.md) | Approved 2026-11-13; native M1 normal use passed; accessibility/privacy and disposable recovery passed |
| Settings | Implemented; [screenshots and fixture checks](evidence/m6-design-completion/README.md) | Approved 2026-11-13; native M1 normal use passed; accessibility/privacy and disposable recovery passed |

For each row, record the reviewed code revision, browser/viewport, synthetic fixture, screenshot path, comparison findings, deviations and their disposition, and review date/result. Shared-shell review and post-redesign functional/accessibility/offline regression results are also required. Do not mark a row accepted merely because an image exists or an earlier functional test passed.

The shared sidebar and all six tab layouts are visually approved. [D1/D2 evidence](evidence/m6-home-sidebar/README.md), [D3/D4 evidence](evidence/m6-search-library/README.md), and [D5/D6 consistency evidence](evidence/m6-design-completion/README.md) contain the screenshots and comparisons. Automated fixture passes and visual approval do not waive the remaining native target-hardware gates.

## Deferred and separate release gates

- The user reported passes for the seven-step browser/accessibility subset on the intended M1. The [hardware checklist](../TARGET_M1_ACCEPTANCE.md) now separates that subset from the full disconnected model, mount-loss, clean-rebuild, and recovery gate after M7.
- Resolve the clean-rebuild blockers in the provisioning track: `make provision-plan` reports 9/11 artifacts ready; Git is unstaged and the Python installer fails macOS package assessment. `make provision-verify` fails until those issues are resolved.

## Review handoff

The M6 change supports U11, U12, and U14 in [the spec](../SPEC.md): cited local chat, a loopback browser dashboard, and controllable local UI memory. The principal changes are the React workspace and local fonts, the FastAPI UI/job/chat routes, and SSD-scoped conversation storage. The API uses Host/Origin/CSRF checks and no-store responses; the browser bundle has no runtime CDN dependency. Tests use temporary roots and injected jobs, so they do not download content or modify the real library. Font licenses and hashes are recorded in [font provenance](../../frontend/src/assets/fonts/README.md). The browser and hardware limitations above must be included in the PR description.

## Manual accessibility and browser sign-off

Use a disposable fixture or reviewed local content. Record browser version, viewport, and pass/fail details without copying prompts or personal files into Git.

1. In Safari or Chrome, set page zoom to 200%. Complete search, open details and a preview, switch tabs, and inspect settings at desktop and narrow widths. Confirm no clipped controls or page-level horizontal scrolling.
2. With VoiceOver enabled, navigate by landmarks and headings; operate search, result selection, content-type filter, job progress, chat, memory settings, and each confirmation by keyboard. Confirm the selected item, errors, model state, and job progress are announced, focus returns sensibly, and Escape/cancel changes nothing.
3. With macOS Reduce Motion and Increase Contrast/forced colors, repeat the primary controls and check visible focus and non-color status text.
4. In browser developer tools, inspect Local Storage, Session Storage, IndexedDB, Cache Storage, and the network request list after a fixture chat. No prompt, response, citation, or conversation artifact should be in browser storage; requests should remain on the loopback origin and chat/history responses should be `Cache-Control: no-store`.
5. Exercise missing catalog/model/app/SSD and failed/canceled jobs in a disposable fixture. Confirm clear status, no unsafe file launch, and unchanged source files. Record the observed result for each case.

## Live Ollama follow-up — 2026-11-12

At the user's request, checks continued on the available development Mac while
the M1 retest was deferred. Verified host: Apple M5, 24 GB RAM, macOS 26.4.1.
The already-installed Ollama 0.40.15 was used; no app or model download or
replacement installation was performed. The staged 0.40.16 installer remains
available for the M1.

- Bootstrap discovered the installed app and started Ollama on 127.0.0.1:11434
  with the SSD model store; the existing gemma3:1b model answered successfully.
- A disposable synthetic SQLite catalog was passed through the real `/api/chat`
  handler and production answer adapter (no injected answer). The keyword query
  `blue notebooks cabinet Cedar` returned HTTP 200 in 2.0 seconds, correctly
  reported seven notebooks, and cited the synthetic source `knowledge/guide.txt`.
- A query with no matching source returned HTTP 503 with the expected explicit
  no-matching-content diagnostic. The successful response had `Cache-Control:
  no-store`. The temporary catalog and conversation memory were removed afterward.
- Toolkit-owned Ollama was stopped after the run. Startup, inference, and shutdown
  ran in one tool session because this environment did not preserve the background
  service across separate calls.

Limitations: this was an in-process HTTP test client plus real loopback inference,
not a browser inspection. Wi-Fi was not disconnected. The current grounded
retriever requires every query token to match the source passage; a natural
language question containing extra words initially returned no matching content.
This is distinct from an Ollama startup failure. Use source keywords for the
pending M1 chat check. M1 installation, offline inference, browser storage/network
inspection, contrast/reduced-motion, and remaining failure scenarios are not
claimed complete by this run.
