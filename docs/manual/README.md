# Packaged Starlight handbook

Install the locked documentation dependencies using the [website build instructions](../site/README.md), then run `make manual` from the checkout. Open `docs/manual/html/index.html` directly, or set `MANUAL_OUTPUT` to a fresh directory. The edition includes chapter HTML, local styles and scripts, the full-text search index, and the files listed in `reference-files.txt`.

The UI packager builds the handbook, extracts its candidate archive, and opens the extracted `manual/index.html` in offline Chrome. It clicks each chapter in the sidebar, validates local targets, searches from inside a chapter, follows a search result, and checks that a body-text query finds the restore guide. A failed check prevents archive publication.

To check another extraction, run `python tests/ui/check_packaged_manual.py /path/to/extracted/manual`. The packaging regression suite runs with `python tests/ui/test_manual_release_gate.py -v`. Both require Chrome and Python Playwright on the build host.
