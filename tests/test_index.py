"""Temporary-SSD tests for the local-only SQLite index."""
import contextlib
import importlib.util
import io
import json
import sqlite3
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock


SRC = Path(__file__).resolve().parents[1] / "scripts" / "index.py"
spec = importlib.util.spec_from_file_location("offline_kit_index", SRC)
index = importlib.util.module_from_spec(spec)
spec.loader.exec_module(index)


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old_root, self.old_db = index.ROOT, index.DB
        index.ROOT = self.root
        index.DB = self.root / "index" / "catalog.sqlite"
        (self.root / "knowledge").mkdir()

    def tearDown(self):
        index.ROOT, index.DB = self.old_root, self.old_db
        self.tmp.cleanup()

    def test_unsupported_vocab_cached_until_changed_or_supported(self):
        vocab = self.root / "knowledge" / "vocab.spm.gz"
        vocab.write_bytes(b"synthetic vocabulary")
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            first = con.execute("SELECT indexed_at,sha256 FROM files").fetchone()
        with mock.patch.object(index, 'sha256', side_effect=AssertionError('unchanged file rehashed')):
            with io.StringIO() as output, contextlib.redirect_stdout(output):
                self.assertFalse(index.scan())
                self.assertIn('new/modified 0, unchanged 1', output.getvalue())
        with sqlite3.connect(index.DB) as con:
            self.assertEqual(first, con.execute("SELECT indexed_at,sha256 FROM files").fetchone())
        vocab.write_bytes(b"changed synthetic vocabulary")
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            self.assertNotEqual(first[1], con.execute("SELECT sha256 FROM files").fetchone()[0])
        with mock.patch.object(index, 'TEXT_EXT', index.TEXT_EXT | {'.gz'}):
            self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            self.assertEqual(con.execute("SELECT parse_status FROM files").fetchone()[0], 'indexed')

    def test_pinned_plaintext_reads_without_reopening_or_moving_offset(self):
        note = self.root / 'note.md'
        note.write_bytes(b'# Example\nblue travel pouch \xff\n')
        with note.open('rb') as handle:
            handle.seek(4)
            real_pread = index.os.pread
            def short_read(fd, count, offset):
                return real_pread(fd, min(count, 3), offset)
            with mock.patch.object(Path, 'read_bytes', side_effect=AssertionError('No path reopen')), \
                 mock.patch.object(index.os, 'pread', side_effect=short_read):
                result = index.extract_text(note, note.stat().st_size, note.name, file_descriptor=handle.fileno())
            self.assertEqual(result, ('# Example\nblue travel pouch \ufffd\n', 'indexed', 'markdown-v1', None))
            self.assertEqual(handle.tell(), 4)

    def test_pinned_plaintext_bounds_binary_and_read_errors(self):
        note = self.root / 'note.txt'
        note.write_bytes(b'x' * (index.MAX_BYTES + 1))
        with note.open('rb') as handle:
            self.assertEqual(index.extract_text(note, 1, note.name, file_descriptor=handle.fileno())[1], 'size_skipped')
            with mock.patch.object(index.os, 'pread', side_effect=OSError('fixture read failure')):
                with self.assertRaises(OSError):
                    index.extract_text(note, 1, note.name, file_descriptor=handle.fileno())
        note.write_bytes(b'hello\0world')
        with note.open('rb') as handle:
            self.assertEqual(index.extract_text(note, 11, note.name, file_descriptor=handle.fileno())[1], 'binary_skipped')

    def test_book_creators_index_offline_and_refresh_when_tags_change(self):
        from offline_kit.content_evidence import Evidence
        from offline_kit.library_lookup import indexed_books
        directory = self.root / 'knowledge/read'
        directory.mkdir()
        book = directory / 'one.epub'

        def write(author):
            with zipfile.ZipFile(book, 'w') as archive:
                archive.writestr('META-INF/container.xml', '<container><rootfile full-path="content.opf"/></container>')
                archive.writestr('content.opf', '<package xmlns:dc="http://purl.org/dc/elements/1.1/">'
                                 '<metadata><dc:title>Test Book</dc:title><dc:creator>' + author +
                                 '</dc:creator></metadata></package>')

        for author in ('First Author', 'Corrected Author'):
            write(author)
            index.scan()
            with contextlib.closing(index.db_connect()) as con:
                records = list(indexed_books(con, Evidence(self.root, con)))
                self.assertEqual([(r['title'], r['authors']) for r in records],
                                 [('Test Book', [author])])
        book.unlink()
        index.scan()
        with contextlib.closing(index.db_connect()) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM book_tags').fetchone()[0], 0)

    def test_rejects_symlinked_source_group_without_indexing_outside_content(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'private.txt').write_text('synthetic private outside content')
        (self.root / 'knowledge').rmdir()
        (self.root / 'knowledge').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(index.StorageError, 'Unsafe source directory'):
            index.scan()
        self.assertFalse(index.DB.exists())

    def test_rejects_symlinked_catalog_directory_and_database(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (self.root / 'index').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(index.StorageError, 'Catalog path is unsafe'):
            index.scan()
        self.assertEqual(list(outside.iterdir()), [])
        (self.root / 'index').unlink()
        (self.root / 'index').mkdir()
        target = outside / 'catalog.sqlite'
        target.write_bytes(b'untouched outside data')
        index.DB.symlink_to(target)
        for action in (index.scan, lambda: index.search('private'), index.verify):
            with self.subTest(action=action), self.assertRaisesRegex(index.StorageError, 'Catalog path is unsafe'):
                action()
        self.assertEqual(target.read_bytes(), b'untouched outside data')

    def test_rejects_symlinked_sqlite_journal_before_modifying_catalog(self):
        self.assertFalse(index.scan())
        original = index.DB.read_bytes()
        outside = self.root / 'outside.txt'
        outside.write_text('untouched')
        Path(str(index.DB) + '-journal').symlink_to(outside)
        with self.assertRaisesRegex(index.StorageError, 'Catalog path is unsafe'):
            index.scan()
        self.assertEqual(index.DB.read_bytes(), original)
        self.assertEqual(outside.read_text(), 'untouched')

    def test_incremental_scan_adds_updates_and_removes_files(self):
        note = self.root / "knowledge" / "note.md"
        note.write_text("first offline record")
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertFalse(index.scan())
            self.assertIn('unchanged 1', output.getvalue())
        note.write_text("updated offline record")
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(index.search("updated"), 0)
            self.assertIn("knowledge/note.md", output.getvalue())
        renamed = self.root / "knowledge" / "renamed-note.md"
        note.rename(renamed)
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(index.search("updated"), 0)
            result = output.getvalue()
            self.assertIn("knowledge/renamed-note.md", result)
            self.assertNotIn("knowledge/note.md", result)
        renamed.unlink()
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(index.search("updated"), 0)
            self.assertIn("No results.", output.getvalue())

    def test_map_packages_are_never_indexed_and_old_rows_are_removed(self):
        package = self.root / 'maps/packages/global-overview'
        package.mkdir(parents=True)
        (package / 'internal.txt').write_text('package-only marker')
        source = self.root / 'maps/raw/region.osm.pbf'
        source.parent.mkdir(parents=True)
        source.write_bytes(b'raw map source')
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            self.assertEqual([row[0] for row in con.execute('SELECT path FROM files')], ['maps/raw/region.osm.pbf'])
            con.execute('INSERT INTO files(path,name,body,size,modified_ns,kind,parse_status) VALUES(?,?,?,?,?,?,?)',
                        ('maps/packages/global-overview/internal.txt', 'internal.txt', 'package-only marker', 19, 1, 'maps', 'indexed'))
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            self.assertEqual([row[0] for row in con.execute('SELECT path FROM files')], ['maps/raw/region.osm.pbf'])

    def test_omits_symlinks_and_secret_named_files(self):
        (self.root / "knowledge" / ".env").write_text("SECRET=value")
        (self.root / "knowledge" / ".env.local").write_text("LOCAL_SECRET=value")
        (self.root / "knowledge" / ".npmrc").write_text("//registry.invalid/:_authToken=fixture")
        credentials = self.root / "knowledge" / ".aws"
        credentials.mkdir()
        (credentials / "credentials").write_text("[default]\naws_secret_access_key=fixture")
        target = self.root / "outside.txt"
        target.write_text("outside")
        (self.root / "knowledge" / "linked.txt").symlink_to(target)
        self.assertFalse(index.scan())
        import sqlite3
        con = sqlite3.connect(index.DB)
        try:
            self.assertEqual(con.execute("SELECT count(*) FROM files").fetchone()[0], 0)
        finally:
            con.close()

    def test_incomplete_repository_clone_is_not_indexed(self):
        repo = self.root / 'knowledge' / 'repos' / 'partial'
        (repo / '.git').mkdir(parents=True)
        (repo / '.clone-in-progress').mkdir()
        (repo / 'README.md').write_text('must stay out of search until publication completes')
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(index.search('publication completes'), 0)
            self.assertIn('No results.', output.getvalue())

    def test_markdown_records_adapter_hash_and_manifest_provenance(self):
        import json
        (self.root / "config").mkdir()
        (self.root / "config" / "library-packs.json").write_text(json.dumps({
            "schema_version": 2,
            "packs": [{"id": "reference", "description": "fixture"}],
            "sources": [{"id": "fixture-doc", "pack": "reference", "connector": "direct_https",
                         "source_url": "https://example.invalid/fixture.md", "destination": "knowledge/fixture.md",
                         "format": "md", "edition": "2026-10", "max_bytes": 1000, "refresh_days": 1, "license": "fixture"}]
        }))
        (self.root / "knowledge" / "fixture.md").write_text("# Offline\nprovenance")
        self.assertFalse(index.scan())
        import sqlite3
        con = sqlite3.connect(index.DB)
        try:
            row = con.execute("SELECT content_id,source_id,source_url,license,sha256,extract_adapter,parse_status,last_verified,archive_path,source_version FROM files").fetchone()
            self.assertEqual(row[:4], ("fixture-doc", "reference", "https://example.invalid/fixture.md", "fixture"))
            self.assertEqual(len(row[4]), 64)
            self.assertEqual(row[5:7], ("markdown-v1", "indexed"))
            self.assertGreater(row[7], 0)
            self.assertIsNone(row[8])
            self.assertEqual(row[9], "2026-10")
            offsets = con.execute("SELECT start_offset,end_offset,locator FROM chunks").fetchall()
            self.assertEqual(offsets, [(0, len("# Offline\nprovenance"), None)])
        finally:
            con.close()

    def test_manifest_verification_date_updates_without_file_change(self):
        import json
        import sqlite3
        (self.root / 'config').mkdir()
        manifest_path = self.root / 'config/library-packs.json'
        data = {'schema_version': 2, 'packs': [{'id': 'reference', 'description': 'fixture'}],
                'sources': [{'id': 'dated', 'pack': 'reference', 'connector': 'direct_https',
                             'source_url': 'https://example.invalid/dated.txt', 'destination': 'knowledge/dated.txt',
                             'format': 'txt', 'max_bytes': 1000, 'refresh_days': 1, 'license': 'fixture',
                             'published_at': '2025-01-01T00:00:00Z', 'verified_at': '2026-01-01T00:00:00Z'}]}
        manifest_path.write_text(json.dumps(data))
        (self.root / 'knowledge/dated.txt').write_text('dated reference')
        self.assertFalse(index.scan())
        data['sources'][0]['verified_at'] = '2026-11-01T00:00:00Z'
        manifest_path.write_text(json.dumps(data))
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            verified = con.execute('SELECT source_verified_at FROM files').fetchone()[0]
        self.assertEqual(verified, 1793491200.0)

    def test_duplicate_content_returns_one_search_result(self):
        (self.root / "knowledge" / "one.txt").write_text("same searchable content")
        (self.root / "knowledge" / "two.txt").write_text("same searchable content")
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            index.search("searchable")
            self.assertEqual(output.getvalue().count("knowledge/"), 1)

    def test_surviving_duplicate_remains_searchable_after_canonical_delete(self):
        one = self.root / 'knowledge' / 'one.txt'
        two = self.root / 'knowledge' / 'two.txt'
        one.write_text('surviving duplicate reference')
        two.write_text(one.read_text())
        self.assertFalse(index.scan())
        one.unlink()
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            index.search('surviving')
            self.assertIn('knowledge/two.txt', output.getvalue())

    def test_zip_secret_names_and_dependency_directories_are_excluded(self):
        archive_path = self.root / 'knowledge' / 'bundle.zip'
        with zipfile.ZipFile(archive_path, 'w') as archive:
            archive.writestr('credentials.json', 'syntheticsecretmarker')
            archive.writestr('node_modules/hidden.txt', 'syntheticdependencymarker')
            archive.writestr('notes/readme.txt', 'allowedreference')
        self.assertFalse(index.scan())
        import sqlite3
        with sqlite3.connect(index.DB) as connection:
            body = connection.execute("SELECT body FROM files WHERE path='knowledge/bundle.zip'").fetchone()[0]
        self.assertNotIn('syntheticsecretmarker', body)
        self.assertNotIn('syntheticdependencymarker', body)
        self.assertIn('allowedreference', body)

    def test_safe_zip_is_searchable_and_zip_slip_is_rejected(self):
        safe = self.root / 'knowledge' / 'safe.zip'
        with zipfile.ZipFile(safe, 'w') as archive:
            archive.writestr('notes/readme.txt', 'archive searchable text')
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            index.search('searchable')
            self.assertIn('knowledge/safe.zip', output.getvalue())
        unsafe = self.root / 'knowledge' / 'unsafe.zip'
        with zipfile.ZipFile(unsafe, 'w') as archive:
            archive.writestr('../escape.txt', 'nope')
        self.assertFalse(index.scan())
        import sqlite3
        con = sqlite3.connect(index.DB)
        try:
            self.assertEqual(con.execute("SELECT parse_status FROM files WHERE path='knowledge/unsafe.zip'").fetchone()[0], 'archive_unsafe')
            archive_path = con.execute("SELECT archive_path FROM files WHERE path='knowledge/safe.zip'").fetchone()[0]
            self.assertEqual(archive_path, 'knowledge/safe.zip')
            self.assertEqual(con.execute("SELECT locator FROM chunks WHERE file_id=(SELECT id FROM files WHERE path='knowledge/safe.zip')").fetchone()[0], 'notes/readme.txt')
        finally:
            con.close()

    def test_html_preserves_blocks_and_comparison_operators(self):
        page = self.root / 'knowledge' / 'structure.html'
        page.write_text('<nav>navigation noise</nav><dt>Widget.copy()</dt><dd><p>Return a shallow copy.</p><p>x &lt; 3 and y &gt; 1</p></dd><dt>Widget.clear()</dt><p>Remove all items.</p>')
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            body = con.execute('SELECT body FROM files').fetchone()[0]
        self.assertIn('Widget.copy()\n\nReturn a shallow copy.', body)
        self.assertIn('x < 3 and y > 1', body)
        self.assertNotIn('navigation noise', body)

    def test_unchanged_html_v1_is_reextracted_once_without_touching_source(self):
        page = self.root / 'knowledge' / 'cached.html'
        page.write_text('<p>First paragraph.</p><p>Second paragraph.</p>')
        original = page.read_bytes()
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            con.execute("UPDATE files SET body='old flattened body',extract_adapter='html-v1'")
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            body, adapter, indexed = con.execute('SELECT body,extract_adapter,indexed_at FROM files').fetchone()
        self.assertEqual((body, adapter), ('First paragraph.\n\nSecond paragraph.', 'html-v2'))
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            self.assertEqual(con.execute('SELECT indexed_at FROM files').fetchone()[0], indexed)
        self.assertEqual(page.read_bytes(), original)

    def test_renamed_legacy_html_updates_body_and_fts_with_new_adapter(self):
        page = self.root / 'knowledge' / 'legacy.html'
        page.write_text('<p>New structured marker.</p><p>Second paragraph.</p>')
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            con.execute("UPDATE files SET body='oldflatmarker',extract_adapter='html-v1'")
        page.rename(page.with_name('renamed.html'))
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            body, adapter = con.execute('SELECT body,extract_adapter FROM files').fetchone()
            self.assertIn('New structured marker.\n\nSecond paragraph.', body)
            self.assertEqual(adapter, 'html-v2')
            self.assertEqual(con.execute("SELECT count(*) FROM files_fts WHERE files_fts MATCH 'oldflatmarker'").fetchone()[0], 0)

    def test_html_cleanup_and_archive_failures_are_reported_safely(self):
        page = self.root / "knowledge" / "page.html"
        page.write_text("<html><style>hidden</style><script>bad()</script><body>Visible&nbsp;text</body></html>")
        corrupt = self.root / "knowledge" / "corrupt.zip"
        corrupt.write_bytes(b"not a zip")
        self.assertFalse(index.scan())
        import sqlite3
        con = sqlite3.connect(index.DB)
        try:
            body, adapter = con.execute("SELECT body,extract_adapter FROM files WHERE path='knowledge/page.html'").fetchone()
            self.assertEqual((body, adapter), ("Visible text", "html-v2"))
            self.assertEqual(con.execute("SELECT parse_status FROM files WHERE path='knowledge/corrupt.zip'").fetchone()[0], "archive_corrupt")
        finally:
            con.close()

    def test_zip_member_limit_fails_closed(self):
        archive = self.root / "knowledge" / "many-members.zip"
        with zipfile.ZipFile(archive, "w") as handle:
            for number in range(10_001):
                handle.writestr(f"files/{number}.txt", "")
        self.assertFalse(index.scan())
        import sqlite3
        con = sqlite3.connect(index.DB)
        try:
            self.assertEqual(con.execute("SELECT parse_status FROM files WHERE path='knowledge/many-members.zip'").fetchone()[0], "archive_unsafe")
        finally:
            con.close()

    def test_bad_zip_members_do_not_block_valid_catalog_updates(self):
        import struct
        good = self.root / 'knowledge/good.txt'
        good.write_text('surviving catalog update')
        for label, field, value, expected in (
                ('encrypted', 'flags', 1, 'archive_encrypted'),
                ('unsupported', 'method', 99, 'archive_unsupported')):
            path = self.root / ('knowledge/' + label + '.zip')
            with zipfile.ZipFile(path, 'w') as archive:
                archive.writestr('note.txt', 'untrusted text')
            raw = bytearray(path.read_bytes())
            central = raw.index(b'PK\x01\x02')
            struct.pack_into('<H', raw, 6 if field == 'flags' else 8, value)
            struct.pack_into('<H', raw, central + (8 if field == 'flags' else 10), value)
            path.write_bytes(raw)
        corrupt = self.root / 'knowledge/corrupt.zip'
        with zipfile.ZipFile(corrupt, 'w') as archive:
            archive.writestr('note.txt', 'original payload')
        raw = corrupt.read_bytes().replace(b'original payload', b'changed! payload')
        corrupt.write_bytes(raw)
        self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            rows = dict(con.execute('SELECT name,parse_status FROM files'))
            self.assertEqual(rows['encrypted.zip'], 'archive_encrypted')
            self.assertEqual(rows['unsupported.zip'], 'archive_unsupported')
            self.assertEqual(rows['corrupt.zip'], 'archive_corrupt')
            self.assertEqual(rows['good.txt'], 'indexed')
        self.assertFalse(index.scan())

    def test_parser_timeout_keeps_catalog_batch_usable(self):
        path = self.root / 'knowledge/slow.zip'
        path.write_bytes(b'fixture')
        (self.root / 'knowledge/good.txt').write_text('still searchable')
        with mock.patch.object(index, '_run_parser', side_effect=index.subprocess.TimeoutExpired('parser', 1)):
            self.assertFalse(index.scan())
        with sqlite3.connect(index.DB) as con:
            rows = dict(con.execute('SELECT name,parse_status FROM files'))
            self.assertEqual(rows['slow.zip'], 'resource_limited')
            self.assertEqual(rows['good.txt'], 'indexed')

    def test_worker_timeout_is_enforced_and_process_reaped(self):
        import subprocess
        import sys
        path = self.root / 'knowledge/slow.zip'
        path.write_bytes(b'fixture')
        real_run = index._run_parser
        def slow_worker(command, fd):
            return real_run([sys.executable, '-c', 'import time; time.sleep(30)'], fd)
        with mock.patch.object(index, 'PARSER_TIMEOUT', .1), \
             mock.patch.object(index, '_run_parser', side_effect=slow_worker):
            self.assertEqual(index.extract_text(path, 7, path.name)[1], 'resource_limited')

    def test_memory_supervisor_kills_and_reaps_over_budget_child(self):
        import sys
        path = self.root / 'knowledge/fixture.txt'
        path.write_text('fixture')
        with path.open('rb') as source, mock.patch.object(index.sys, 'platform', 'darwin'), \
             mock.patch.object(index, '_parser_rss', return_value=513 * 1024 * 1024):
            with self.assertRaises(index.subprocess.TimeoutExpired):
                index._run_parser([sys.executable, '-c', 'import time; time.sleep(30)'], source.fileno())

    def test_real_pdf_worker_handles_valid_and_encrypted_files(self):
        try:
            from pypdf import PdfWriter
        except ImportError:
            self.skipTest('optional pypdf is unavailable')
        for encrypted in (False, True):
            path = self.root / ('knowledge/encrypted.pdf' if encrypted else 'knowledge/blank.pdf')
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            if encrypted:
                writer.encrypt('fixture-password')
            with path.open('wb') as output:
                writer.write(output)
            result = index.extract_text(path, path.stat().st_size, path.name)
            self.assertEqual(result[1], 'pdf_encrypted' if encrypted else 'indexed')

    def test_zip_extracted_output_budget(self):
        path = self.root / 'knowledge/bounded.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('note.txt', 'x' * 100)
        with mock.patch.object(index, 'MAX_EXTRACTED_BYTES', 50):
            self.assertEqual(index._extract_text(path, path.stat().st_size, path.name)[1], 'resource_limited')

    def test_archive_input_budget_precedes_worker_launch(self):
        path = self.root / 'knowledge/large.zip'
        with mock.patch.object(index, '_run_parser') as worker:
            self.assertEqual(index.extract_text(path, index.MAX_ARCHIVE_BYTES + 1, path.name)[1], 'size_skipped')
        worker.assert_not_called()

    def test_pdf_page_citation_and_encrypted_pdf_status(self):
        patcher = mock.patch.object(index, "extract_text", index._extract_text)
        patcher.start()
        self.addCleanup(patcher.stop)
        pdf = self.root / "knowledge" / "guide.pdf"
        pdf.write_bytes(b"fixture pdf")

        class Page:
            def __init__(self, text): self.text = text
            def extract_text(self): return self.text

        class Reader:
            is_encrypted = False
            pages = [Page("first page"), Page("needle on page two")]

        with mock.patch.object(index, "PdfReader", return_value=Reader()):
            self.assertFalse(index.scan())
        import sqlite3
        con = sqlite3.connect(index.DB)
        try:
            body, status = con.execute("SELECT body,parse_status FROM files WHERE path='knowledge/guide.pdf'").fetchone()
            self.assertIn("[page 2]", body)
            self.assertIn("needle on page two", body)
            self.assertEqual(status, "indexed")
            self.assertEqual(con.execute("SELECT locator FROM chunks WHERE file_id=(SELECT id FROM files WHERE path='knowledge/guide.pdf') ORDER BY ordinal").fetchall(), [("1",), ("2",)])
        finally:
            con.close()
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(index.search('needle', json_output=True), 0)
            result = json.loads(output.getvalue())
        self.assertEqual(result[0]['path'], 'knowledge/guide.pdf')
        self.assertEqual(result[0]['locations'], ['2'])
        self.assertEqual(result[0]['parse_status'], 'indexed')
        class EncryptedReader:
            is_encrypted = True
        encrypted = self.root / "knowledge" / "locked.pdf"
        encrypted.write_bytes(b"fixture encrypted pdf")
        with mock.patch.object(index, "PdfReader", return_value=EncryptedReader()):
            self.assertFalse(index.scan())
        con = sqlite3.connect(index.DB)
        try:
            self.assertEqual(con.execute("SELECT parse_status FROM files WHERE path='knowledge/locked.pdf'").fetchone()[0], "pdf_encrypted")
        finally:
            con.close()

    def test_scan_rolls_back_all_changes_after_a_file_error(self):
        note = self.root / "knowledge" / "note.txt"
        note.write_text("old searchable text")
        self.assertFalse(index.scan())
        note.write_text("new searchable text")
        broken = self.root / "knowledge" / "broken.txt"
        broken.write_text("cannot index")
        real_extract = index.extract_text
        def fail_broken(path, size, filename):
            if filename == "broken.txt":
                raise OSError("simulated read failure")
            return real_extract(path, size, filename)
        with mock.patch.object(index, "extract_text", side_effect=fail_broken):
            self.assertTrue(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            index.search("old")
            self.assertIn("knowledge/note.txt", output.getvalue())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            index.search("new")
            self.assertIn("No results.", output.getvalue())

    def test_verify_filters_and_json_output(self):
        (self.root / "config").mkdir()
        (self.root / "config" / "library-packs.json").write_text(json.dumps({
            "schema_version": 2,
            "packs": [{"id": "reference", "description": "fixture"}],
            "sources": [{"id": "local-source", "pack": "reference", "connector": "direct_https",
                         "source_url": "https://example.invalid/local.txt", "destination": "knowledge/local.txt",
                         "format": "txt", "max_bytes": 1000, "refresh_days": 1, "license": "fixture"}],
        }))
        (self.root / "knowledge" / "local.txt").write_text("filterable offline record")
        (self.root / "repositories").mkdir()
        (self.root / "repositories" / "repo.txt").write_text("filterable repository record")
        self.assertFalse(index.scan())
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(index.search("filterable", kind="repositories", json_output=True), 0)
            data = json.loads(output.getvalue())
        self.assertEqual([row["path"] for row in data], ["repositories/repo.txt"])
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(index.search("filterable", source="reference", json_output=True), 0)
            data = json.loads(output.getvalue())
        self.assertEqual([row["path"] for row in data], ["knowledge/local.txt"])
        with io.StringIO() as output, contextlib.redirect_stdout(output):
            self.assertEqual(index.search("filterable", after=time.time() + 60, json_output=True), 0)
            self.assertEqual(json.loads(output.getvalue()), [])
        self.assertEqual(index.verify(), 0)
        (self.root / "knowledge" / "local.txt").write_text("tampered")
        self.assertEqual(index.verify(), 1)

    def test_scan_search_are_local_and_do_not_launch_commands(self):
        note = self.root / 'knowledge' / 'local-only.md'
        note.write_text('offline-only acceptance marker')
        with mock.patch('socket.socket', side_effect=AssertionError('network access attempted')), \
                mock.patch('subprocess.run', side_effect=AssertionError('subprocess launched')), \
                mock.patch('subprocess.Popen', side_effect=AssertionError('process launched')):
            self.assertFalse(index.scan())
            with io.StringIO() as output, contextlib.redirect_stdout(output):
                self.assertEqual(index.search('acceptance marker'), 0)
                self.assertIn('offline-only', output.getvalue())
            self.assertEqual(index.verify(), 0)

    def test_scan_omits_map_glyphs_and_application_source(self):
        paths = [
            'maps/packages/global-overview/fonts/Noto Sans/0-255.pbf',
            'projects/offline-lab/main.py',
            'repositories/offline-kit/src/main.py',
            'knowledge/docs/OFFLINK-Docs-PDF-verification.pdf',
            'maps/raw/region.osm.pbf',
            'projects/example/main.py',
        ]
        for relative in paths:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b'fixture')
        index.scan()
        with sqlite3.connect(self.root / 'index/catalog.sqlite') as con:
            indexed = {row[0] for row in con.execute('SELECT path FROM files')}
        self.assertEqual(indexed, {'maps/raw/region.osm.pbf', 'projects/example/main.py'})

    def test_explicit_workspace_scan_does_not_change_default_catalog(self):
        other = self.root / 'rehearsal'
        (other / 'knowledge').mkdir(parents=True)
        (other / 'knowledge/note.txt').write_text('isolated rehearsal document')
        self.assertEqual(index.scan(root=other), 0)
        self.assertEqual(index.ROOT, self.root)
        self.assertFalse(index.DB.exists())
        with sqlite3.connect(other / 'index/catalog.sqlite') as connection:
            self.assertEqual(connection.execute('SELECT path FROM files').fetchall(),
                             [('knowledge/note.txt',)])

    def test_explicit_workspace_scan_rejects_symlinked_catalog(self):
        other = self.root / 'rehearsal'
        other.mkdir()
        (other / 'index').symlink_to(self.root / 'knowledge', target_is_directory=True)
        with self.assertRaisesRegex(index.StorageError, 'Catalog path is unsafe'):
            index.scan(root=other)
        self.assertEqual(list((self.root / 'knowledge').iterdir()), [])
