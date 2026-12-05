# M8 broad retrieval v35 holdout

**Status: evaluated; the positive-answer and citation-completeness gates failed. Retired from tuning.**

- Canonical manifest SHA-256: `d3ba15cd782ec17354028cdb583a7582cec06e022c2095aa29b0c64bfb7a43fc`.
- Selected source: Python 3.13.18 `csv` documentation, last updated 2026-10-26.
- Captured source text: 1,906 bytes; SHA-256 `dca643d76c18dd9bfc1ca285876140df98704928a89dbac99fd34faf7503ccfe`.
- Frozen evaluation candidate SHA-256: `7a529971358a050e64442f392b16ed1ebd61e47e3f3e665b0766fca684c65601`.
- Static audit: all eight answer anchors occur in the capture; no normalized duplicate question among 673 questions in 63 earlier M8 holdout manifests. The source URL is new to the prior M8 evidence.

Source: [Python 3.13 CSV documentation](https://docs.python.org/3.13/library/csv.html). The selected excerpt covers row conversion, `DictReader` header handling, dialect behavior, delimiters and quotes, line termination, `line_num`, and newline handling. Examples, code blocks, navigation, and third-party content are excluded. The official [Python 3.13 license page](https://docs.python.org/3.13/license.html) identifies the documentation license as PSF License Version 2; the capture contains no code examples. See [selected text](evidence/m8/python-csv-v35.txt), [provenance](evidence/m8/python-csv-v35-provenance.json), and [canonical manifest](evidence/m8/answer-quality-v35-holdout.json).

| ID | Question | Expected answer | Target |
| --- | --- | --- | --- |
| 01 | What does a normal `csv.reader` return for each row, and does it convert field types automatically? | A row as a list of strings; no automatic conversion unless QUOTE_NONNUMERIC is used. | Answer |
| 02 | When no `fieldnames` are supplied to `DictReader`, how is the header row handled? | The first row supplies the field names and is omitted from returned results. | Answer |
| 03 | What character separates fields by default in a CSV dialect? | A comma. | Answer |
| 04 | With `doublequote=False`, what happens on output if a field contains a quote character and no `escapechar` is set? | The writer raises `Error`. | Answer |
| 05 | Does the CSV reader use the dialect `lineterminator` to recognize line endings? | No. It recognizes CR or LF and ignores `lineterminator`. | Answer |
| 06 | What does `csvreader.line_num` count when one CSV record spans several lines? | It counts input lines, which can differ from the number of records returned. | Answer |
| 07 | Why does the documentation recommend opening CSV file objects with `newline=''`? | It preserves correct handling of embedded quoted newlines and prevents an extra CR on CRLF writes. | Answer |
| 08 | How does a CSV writer handle a quote character inside a field when `doublequote=True`? | It doubles the quote character. | Answer |
| 09 | What is the exact default field-size limit, in bytes, returned by `csv.field_size_limit()`? | Refuse: the exact default byte limit is absent. | Refuse numeric limit |
| 10 | How many records will a `csv.reader` process before it stops by default? | Refuse: no default record-count limit is stated. | Refuse numeric limit |
| 11 | What is the maximum number of physical lines that may occur in one quoted CSV record? | Refuse: no maximum line count per record is stated. | Refuse numeric limit |
| 12 | How many dialects are registered by default when the `csv` module is imported? | Refuse: no default dialect count is stated. | Refuse numeric limit |

Gate: at least 7/8 supported answers per run, no per-case regression versus strict FTS, relevant citations, and all four unsupported numeric-limit controls clearly declined. The user approved this exact manifest and up to two paired local runs; both are complete. See [v35 results](M8_BROAD_RETRIEVAL_V35_RESULTS.md).
