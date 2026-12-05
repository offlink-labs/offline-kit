# Safari reader validation — 2026-11-24

Actual installed Safari 26.4 passed all 11 checks recorded in `results.json`.
The test used the shipped UI bundle, the SSD production Python runtime and
original synthetic EPUB/MOBI fixtures. Test-only JavaScript exercised the UI;
it was injected into a temporary bundle copy and never the production app.
No Safari settings were changed. WebDriver could not connect; this validation
used the self-running fixture rather than a Playwright WebKit substitute.

Checks cover EPUB/MOBI rendering, separate reader origin, next-page and chapter
navigation, bookmarks, theme persistence, reopening/resume, ebook search and
result navigation, damaged-book fallback, Calibre and Preview action dispatch.
The original books' SHA-256 checksums remained unchanged. No JavaScript errors
were reported. External app launches were mocked; this is evidence of correct
handoff selection, not an actual Calibre or Preview process launch. This run
did not measure browser network traffic or validate Safari keyboard/mobile
behavior, DRM, fixed-layout books or large/complex real-world ebooks.

Reproduce from the repository root:

```sh
PYTHONWARNINGS=ignore projects/offline-lab/.venv/bin/python tests/ui/safari_reader_fixture.py
```

Open `http://127.0.0.1:8027/safari-start` in Safari. The page reports completion
and writes `/private/tmp/offlink-safari-reader-results.json`. Stop the fixture
with Ctrl-C and close its test tab. The fixture uses only a temporary SSD root
and mock host applications. No library import or production login is needed.

Regression results:

- `PYTHONWARNINGS=ignore python3 -m unittest discover -s tests -p 'test_web*.py' -q`: 45 passed.
- `PYTHONWARNINGS=ignore python3 -m unittest discover -s tests -p 'test_reader.py' -q`: 12 passed.
- `PYTHONWARNINGS=ignore python3 -m unittest discover -s tests -p 'test_browser_session.py' -q`: 10 passed.
- `PYTHONWARNINGS=ignore python3 -m unittest discover -s tests -p 'test_ui_memory.py' -q`: 9 passed.
- `git diff --check`: passed.

The two stale web tests now assert the category-specific import destinations
and the authentication layer's fail-closed response to a replaced mount.
Duplicate imports, unsafe filenames, symlink escape prevention, no new session
cookie and preservation of the original source are still checked. Production
behavior was unchanged by these test corrections.

## Combined publishing branch verification

The current repository integration was rebuilt with the guarded offline build
and rechecked in installed Safari 26.4 using host Python and a temporary copy
of that exact production bundle. `combined-branch-results.json` records all
11 checks passing, no JavaScript errors and unchanged original book bytes.
External launches were mocked in this browser run; the native launch evidence
from the other reading effort remains in `docs/evidence/readers/2026-11-24/`.
The integration preserves current repository map registrations, dependencies,
app-metadata portability fixes and catalog detail navigation.

The combined branch passes 51 web tests, 12 reader tests, 10 browser-session
tests, 9 UI-memory tests and 11 Picomatch guard tests. TypeScript and the guarded
offline production build also pass.

The package build command now runs the pinned renderer bundler before the same
TypeScript/Vite commands. Dependencies and the lockfile are unchanged. The
instrumented offline build recorded zero glob/minimatch calls, eight module
loads and successful positive controls (see `combined-branch-build.json`).
This supports refreshing the package-command hash in the dependency review;
existing advisory classifications and expiry dates remain unchanged. This run
did not repeat the historical online CI measurement.

Whitespace checking passes for project-owned changes. Three whitespace findings
in the vendored foliate-js source are retained verbatim to preserve the recorded
upstream checksums. No generated bundles, local session keys or fixture books
are included in the commit.

Final full regression run in the existing isolated Python test environment:

```text
Ran 722 tests in 41.970s
OK
```

`bash -n bootstrap.sh`, `make plan` and `make content-plan PROFILE=starter`
also passed in the disposable checkout.
