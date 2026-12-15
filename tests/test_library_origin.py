"""Library origin evidence on generated workspaces, without remote lookups."""
from contextlib import closing
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
import test_content_install as fixtures
from offline_kit.content_install import InstallStore
from offline_kit.library_origin import library_origins, _EvidenceStore
from offline_kit.sample_library import SampleLibrary, PREFIX
from scripts.storage import path_identity


def row(root, path):
    file = root / path
    info = file.stat()
    return dict(path=path, sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                size=info.st_size, modified_ns=info.st_mtime_ns)


def evidence(item):
    return item['path'], item['sha256'], item['size']


class LibraryOriginTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.base / 'workspace'
        self.root.mkdir()
        self.identity = path_identity(self.root)

    def test_unmanaged_requires_explicit_enrollment_and_current_file(self):
        path = 'projects/local.txt'
        file = self.root / path
        file.parent.mkdir()
        file.write_bytes(b'mine')
        item = dict(row(self.root, path), source_id='personal', origin='personal',
                    kind='projects', readiness='Ready offline', entry_type='file')
        self.assertEqual(library_origins(self.root, self.identity)(item), 'unknown')
        classify = library_origins(self.root, self.identity, personal=[evidence(item)])
        self.assertEqual(classify(item), 'personal')
        for change in (dict(sha256=None), dict(size=0), dict(modified_ns=0), dict(path='../local.txt')):
            self.assertEqual(classify(dict(item, **change)), 'unknown')
        os.utime(file, ns=(1, 1))
        self.assertEqual(classify(item), 'unknown')
        self.assertEqual(list(self.root.iterdir()), [file.parent])

    def test_real_sample_install_is_bundled_and_never_a_download(self):
        backend = self.base / 'Resources/backend'
        backend.mkdir(parents=True)
        bundle = backend.parent / 'samples'
        shutil.copytree(ROOT / 'resources/sample-library', bundle)
        sample = SampleLibrary(backend, self.root)
        sample.install()
        with closing(sqlite3.connect(self.root / 'index/catalog.sqlite')) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(r) for r in db.execute('SELECT path,sha256,size,modified_ns FROM files')]
        self.assertEqual(len(rows), 3)
        classify = library_origins(self.root, self.identity, resource_root=backend)
        self.assertEqual([classify(r) for r in rows], ['bundled'] * 3)
        self.assertEqual(library_origins(self.root, self.identity)(rows[0]), 'bundled')
        (bundle / 'welcome.md').write_text('changed')
        self.assertEqual(library_origins(self.root, self.identity, resource_root=backend)(rows[0]), 'unknown')

    def test_manifest_match_conflict_unsafe_alias_and_same_name_replacement(self):
        path = PREFIX + 'welcome.md'
        file = self.root / path
        file.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / 'resources/sample-library/welcome.md', file)
        item = row(self.root, path)
        classify = library_origins(self.root, self.identity)
        self.assertEqual(classify(item), 'bundled')
        self.assertEqual(library_origins(self.root, self.identity, personal=[evidence(item)])(item), 'unknown')
        other = self.base / 'other'
        file.rename(other)
        file.symlink_to(other)
        self.assertEqual(classify(item), 'unknown')
        file.unlink()
        other.rename(file)
        self.root.rename(self.base / 'offline')
        self.root.mkdir()
        self.assertEqual(classify(item), 'unknown')

    def test_no_claim_from_a_corrupt_or_oversized_registry(self):
        registry = self.root / 'runtime/content/registry.json'
        registry.parent.mkdir(parents=True)
        file = self.root / 'sample.txt'
        file.write_bytes(b'fixture')
        item = row(self.root, 'sample.txt')
        for value in ('{', '{"active":{},"active":{}}', '[]'):
            registry.write_text(value)
            self.assertEqual(library_origins(self.root, self.identity, personal=[evidence(item)])(item), 'unknown')
        registry.write_text('{"schema_version":1,"active":{},"assets":{},"history":[]}')
        with patch.object(_EvidenceStore, 'remaining', 2):
            self.assertEqual(library_origins(self.root, self.identity, personal=[evidence(item)])(item), 'unknown')


class DownloadOriginTests(unittest.TestCase):
    setUp = fixtures.ContentInstallTests.setUp
    tearDown = fixtures.ContentInstallTests.tearDown
    plan = fixtures.ContentInstallTests.plan
    install = fixtures.ContentInstallTests.install

    def test_verified_receipt_bound_to_current_bytes_and_active_pack(self):
        self.install()
        root = self.root.resolve()
        identity = path_identity(root)
        item = row(root, 'knowledge/reference/one.txt')
        with patch.object(InstallStore, 'hash', side_effect=AssertionError('rehashing on browse')):
            classify = library_origins(root, identity)
            self.assertEqual(classify(item), 'downloaded')
            self.assertEqual(classify(dict(item, sha256='0'*64)), 'unknown')
            self.assertEqual(library_origins(root, identity, personal=[evidence(item)])(item), 'unknown')
        registry = self.store.registry()
        registry['active'] = {}
        self.store.write('runtime/content/registry.json', registry)
        self.assertEqual(library_origins(root, identity)(item), 'unknown')
