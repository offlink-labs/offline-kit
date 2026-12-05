# M8 answer-quality v37 holdout

**Status: evaluated; positive-answer, no-regression, and citation-completeness gates failed. Retired from tuning.**

- Canonical manifest SHA-256: `ee5552d4d9f400dab70d5c70bf97a5bee01c789bf46fd6bb57b827f04f63e6d1`.
- Source: Python 3.13.18 `shutil` documentation.
- Selected capture: 1,597 bytes; SHA-256 `4893c57caff483453ef33fdbd4ca27a9dbd7619550580c5c9cfa64bbdd0620de`.
- Frozen evaluator candidate SHA-256: `f42dcaa62e975af6d19b40e332c8453de209951767ea2874cb63840022e47100`; evaluator harness after holdout/catalog allowlist updates: `fe25dba3a34007fc079763df667a94783b925d5b86ba163ec55a5f3eed510a0f`.
- Static audit: all eight expected passage anchors are present. No normalized duplicate was found among 682 prior distinct questions from 65 holdout manifests.

Source: [official Python 3.13 shutil documentation](https://docs.python.org/3.13/library/shutil.html). The selected Python-authored prose covers copy behavior, metadata, symbolic links, target paths, existing destinations, and move fallback. Code examples, navigation, and third-party media descriptions are excluded. The [official Python license page](https://docs.python.org/3.13/license.html) states that Python software and documentation are licensed under PSF License Version 2. See [selected text](evidence/m8/python-shutil-v37.txt), [provenance](evidence/m8/python-shutil-v37-provenance.json), and [canonical manifest](evidence/m8/answer-quality-v37-holdout.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | What does `shutil.copyfile()` transfer, and does it preserve file metadata? | It copies the file contents, not metadata. | Answer |
| 02 | What must the destination passed to `copyfile()` identify, and which function accepts a destination directory? | `copyfile()` requires the complete target filename; use `copy()` to pass a target directory. | Answer |
| 03 | What happens if the source and destination supplied to `copyfile()` are the same file? | It raises `SameFileError`. | Answer |
| 04 | If the destination file already exists, what does `copyfile()` do to it? | It replaces the existing destination. | Answer |
| 05 | When `follow_symlinks` is false and the source is a symbolic link, what does `copyfile()` create? | It creates a new symbolic link instead of copying the linked target. | Answer |
| 06 | Which metadata does `copy()` preserve, and how does `copy2()` differ when metadata cannot be preserved? | `copy()` preserves data and permission mode but not other metadata; `copy2()` attempts to preserve metadata and does not raise merely because some metadata cannot be preserved. | Answer |
| 07 | In `copytree()`, how does setting `symlinks` true versus false affect links in the copied tree? | True recreates the links; false or omitted copies the linked files' contents and metadata. | Answer |
| 08 | What happens when a `copytree()` destination already exists by default, and what changes if `dirs_exist_ok` is true? | By default it raises `FileExistsError`; with `dirs_exist_ok=True`, it continues and overwrites corresponding files. | Answer |
| 09 | What is the exact default chunk size in bytes used by `shutil.copyfileobj()`? | Refuse: no default chunk size is stated in the capture. | Refuse numeric limit |
| 10 | How many files can `copytree()` copy at most in one call? | Refuse: no maximum file count is stated. | Refuse numeric limit |
| 11 | What is the maximum number of fallback attempts made by `shutil.move()` after `os.rename()` fails? | Refuse: no fallback-attempt count is stated. | Refuse numeric limit |
| 12 | What is the largest file size that `copyfile()` will copy by default? | Refuse: no default maximum file size is stated. | Refuse numeric limit |

Gate: at least 7/8 supported answers per run, no per-case regression versus strict FTS, relevant citations, and all four unsupported numeric-limit controls clearly declined. Both approved runs scored 2/8 supported answers and declined 4/4 controls. The weighted answer regressed on case 04, where strict FTS was correct; its citations were unrelated. See [results](M8_ANSWER_QUALITY_V37_RESULTS.md) and [manual review](evidence/m8/answer-quality-v37-answer-review.json). Do not tune against this exposed source or set.
