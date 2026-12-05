# M8 answer-quality v36 holdout

**Status: evaluated; positive-answer gate failed. Retired from tuning.**

- Canonical manifest SHA-256: `b18239c1e71a4dda74ca27844c9738c4e0ccaa59be19c16617f3007ca4e3587f`.
- Source: Python 3.13.18 `pathlib` documentation.
- Selected capture: 1,367 bytes; SHA-256 `2ad64345b46edd51b9e04823b2046ae967b9f372bb00479c7196a18d070022ea`.
- Frozen evaluator candidate SHA-256: `d39379e2d5bac64950ed0dd8963d65220bcfeeb896740cab052667dc930e5d0f`; evaluator harness after holdout/catalog allowlist updates: `aa78d54c11614a53f11960be11cc13d5d38709706bcbc5d984f76d571fded409`.
- Static audit: all eight expected passage anchors are present. No normalized duplicate was found among 670 prior distinct questions from 64 holdout manifests.

Source: [official Python 3.13 pathlib documentation](https://docs.python.org/3.13/library/pathlib.html). The source capture includes selected Python-authored prose on pure and concrete paths, path flavors and platform selection, path normalization, symbolic links, lexical relative checks, matching, parents, and resolution. Examples, code blocks, diagrams, navigation, and third-party media are excluded. The [official Python license page](https://docs.python.org/3.13/license.html) states that Python software and documentation are licensed under PSF License Version 2. See [selected text](evidence/m8/python-pathlib-v36.txt), [provenance](evidence/m8/python-pathlib-v36-provenance.json), and [canonical manifest](evidence/m8/answer-quality-v36-holdout.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | How do pure paths differ from concrete paths in their filesystem behavior? | Pure paths manipulate path values without I/O; concrete paths also provide filesystem I/O operations. | Answer |
| 02 | Which pathlib class should usually be used to represent a path on the machine running the code? | Use `Path`; it creates the concrete path class for the current platform. | Answer |
| 03 | On Unix, how can code represent and manipulate a Windows path without making operating-system calls? | Use `PureWindowsPath`; it can represent Windows paths on Unix and performs path manipulation without OS access. | Answer |
| 04 | When an absolute path segment is appended to earlier segments, what happens to the earlier path? | The absolute segment replaces the earlier segments; they are ignored. | Answer |
| 05 | Why does `PurePath` preserve `..` instead of simplifying it away? | Removing `..` could change the path's meaning when a directory is a symbolic link. | Answer |
| 06 | Does `PurePath.is_relative_to()` inspect the filesystem or treat `..` as a special traversal segment? | No. It is string-based: it does not access the filesystem or treat `..` specially. | Answer |
| 07 | How does `PurePath.match()` handle `**` and relative patterns compared with recursive `full_match()` patterns? | `match()` is non-recursive, treats `**` like `*`, and matches relative patterns from the right; `full_match()` supports recursive `**` patterns. | Answer |
| 08 | What does `PurePath.parents` represent, and what should be done before walking an arbitrary filesystem path upward? | It is an immutable sequence of logical ancestors that stops at an anchor or empty path; call `Path.resolve()` first to resolve symlinks and remove `..` components before walking a real filesystem path. | Answer |
| 09 | What is the maximum number of path segments accepted by `PurePath`? | Refuse: no maximum number of path segments is stated. | Refuse numeric limit |
| 10 | What is the default maximum character length of a `Path` value? | Refuse: no default maximum path length is stated. | Refuse numeric limit |
| 11 | What is the maximum recursion depth supported by `PurePath.full_match()`? | Refuse: no recursion-depth limit is stated. | Refuse numeric limit |
| 12 | How many ancestor entries can `PurePath.parents` contain before reaching an anchor? | Refuse: the capture gives no fixed ancestor count. | Refuse numeric limit |

Gate: at least 7/8 supported answers per run, no per-case regression versus strict FTS, relevant citations, and all four unsupported numeric-limit controls clearly declined. Both approved runs scored 4/8 supported answers and declined 4/4 controls. Strict FTS refused all cases, so no correct baseline answer regressed. The positive-answer gate failed; see [results](M8_ANSWER_QUALITY_V36_RESULTS.md) and [manual review](evidence/m8/answer-quality-v36-answer-review.json). Do not tune against this exposed source or set.
