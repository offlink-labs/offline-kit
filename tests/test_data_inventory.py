"""Inventory drift checks use source copies and synthetic values, never the SSD state."""
from contextlib import contextmanager
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import check_data_inventory as inventory


class DataInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / inventory.INVENTORY).read_text())
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        sources = {e['path'] for row in cls.data['stores'] + cls.data['operations'] for e in row['evidence']}
        sources |= {'scripts/storage.py', 'scripts/recovery.py', 'src/offline_kit/path_roles.py', 'src/offline_kit/diagnostics.py'}
        sources |= {f'scripts/{name}' for name in ('ai.py', 'library.py', 'repos.py', 'install_signed.py', 'provision.py')}
        for directory, suffixes in (('src/offline_kit', {'.py'}), ('frontend/src', {'.ts', '.tsx'}), ('packages/ui/src', {'.ts', '.tsx'})):
            sources |= {p.relative_to(ROOT).as_posix() for p in (ROOT / directory).rglob('*') if p.suffix in suffixes}
        for source in sources:
            destination = cls.root / source
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / source, destination)

    @contextmanager
    def changed_source(self, source, transform):
        path = self.root / source
        old = path.read_text() if path.exists() else None
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(transform(old or ''))
        try:
            yield
        finally:
            if old is None:
                path.unlink()
            else:
                path.write_text(old)

    def assert_invalid(self, text, data=None):
        errors = inventory.validate(data if data is not None else self.data, self.root)
        self.assertTrue(any(text in e for e in errors), errors)

    def test_current_inventory_and_generated_document(self):
        self.assertEqual(inventory.validate(self.data, self.root), [])
        self.assertEqual(inventory.render(self.data), (ROOT / inventory.DOCUMENT).read_text())

    def test_missing_classification_and_lifecycle_block(self):
        for field in ('classification', 'owner', 'sensitivity', 'fields', 'default', 'format', 'lifecycle'):
            with self.subTest(field=field):
                data = copy.deepcopy(self.data)
                del data['stores'][0][field]
                self.assert_invalid('workspace-boundary:', data)

    def test_native_session_state_requires_classification(self):
        data = copy.deepcopy(self.data)
        data['stores'] = [s for s in data['stores'] if s['id'] != 'native-offline-session']
        self.assert_invalid('Unclassified native admission/session state', data)

    def test_duplicate_and_unknown_policy_block(self):
        data = copy.deepcopy(self.data)
        data['stores'].append(data['stores'][0])
        self.assert_invalid('duplicate store IDs', data)
        data = copy.deepcopy(self.data)
        data['stores'][0]['lifecycle']['backup'] = 'invented'
        self.assert_invalid('unknown lifecycle policy', data)

    def test_new_role_requires_classification(self):
        with self.changed_source('src/offline_kit/path_roles.py', lambda s:s.replace("'workspace': Role", "'unclassified': Role('workspace', 'new-data', True),\n        'workspace': Role")):
            self.assert_invalid('Unclassified or stale path roles')

    def test_changed_role_location_requires_review(self):
        with self.changed_source('src/offline_kit/path_roles.py', lambda s:s.replace("'runtime/ui/state.sqlite'", "'host/ui.sqlite'")):
            self.assert_invalid('changed role location')

    def test_new_ui_table_requires_classification(self):
        with self.changed_source('src/offline_kit/ui_memory.py', lambda s:s + '\nUNREVIEWED = "CREATE TABLE secrets (secret TEXT)"\n'):
            self.assert_invalid('Unclassified or stale UI tables')

    def test_new_ui_column_requires_classification(self):
        with self.changed_source('src/offline_kit/ui_memory.py', lambda s:s.replace('display_name TEXT, updated_at TEXT', 'display_name TEXT, secret TEXT, updated_at TEXT')):
            self.assert_invalid('Unclassified or stale UI columns: settings')

    def test_new_browser_storage_access_requires_classification(self):
        with self.changed_source('frontend/src/Unreviewed.ts', lambda s:"sessionStorage.setItem('secret', 'fixture');"):
            self.assert_invalid('Unclassified or stale browser accesses')

    def test_new_network_interface_requires_classification(self):
        with self.changed_source('src/offline_kit/unreviewed.py', lambda s:'import httpx\n'):
            self.assert_invalid('Unclassified or stale network interfaces')

    def test_missing_operation_payload_and_mapping_block(self):
        data = copy.deepcopy(self.data)
        del data['operations'][0]['payload']
        self.assert_invalid('missing payload', data)
        data = copy.deepcopy(self.data)
        data['network_interfaces'][0]['operations'] = ['unknown']
        self.assert_invalid('unclassified operation', data)

    def test_new_diagnostic_event_field_requires_classification(self):
        with self.changed_source('src/offline_kit/diagnostics.py', lambda s:s.replace("'severity', 'duration_ms'}", "'severity', 'duration_ms', 'raw_path'}")):
            self.assert_invalid('Unclassified diagnostic event acceptance field')

    def test_new_diagnostic_report_field_requires_classification(self):
        with self.changed_source('src/offline_kit/diagnostics.py', lambda s:s.replace("'schema_version': 1,", "'secret': 'fixture', 'schema_version': 1,")):
            self.assert_invalid('Unclassified or stale diagnostic report_fields')

    def test_new_diagnostic_event_code_requires_classification(self):
        with self.changed_source('src/offline_kit/diagnostics.py', lambda s:s.replace('EVENTS = {', "EVENTS = {'new_event': ('backend', 'info'),")):
            self.assert_invalid('Unclassified diagnostic event code')

    def test_backup_scope_change_requires_review(self):
        with self.changed_source('scripts/recovery.py', lambda s:s.replace("INCLUDED = ('config',", "INCLUDED = ('runtime/ui', 'config',")):
            self.assert_invalid('Backup inclusion classification drift')

    def test_stale_evidence_and_unknown_journey_store_block(self):
        data = copy.deepcopy(self.data)
        data['stores'][0]['evidence'][0]['contains'] = 'nonexistent implementation anchor'
        self.assert_invalid('stale evidence anchor', data)
        data = copy.deepcopy(self.data)
        data['journeys']['restore']['stores'].append('unknown')
        self.assert_invalid('restore: missing/unknown stores', data)

    def test_missing_browser_journey_mappings_block(self):
        for journey, field, mapping in (
            ('indexing', 'stores', 'diagnostics'),
            ('indexing', 'operations', 'local-browser-api'),
            ('export', 'operations', 'local-browser-api'),
        ):
            with self.subTest(journey=journey, mapping=mapping):
                data = copy.deepcopy(self.data)
                data['journeys'][journey][field].remove(mapping)
                self.assert_invalid(f'{journey}: missing {mapping}', data)

    def test_check_is_read_only_and_stale_generated_document_fails(self):
        config = self.root / inventory.INVENTORY
        config.parent.mkdir(parents=True, exist_ok=True)
        config.write_text(json.dumps(self.data))
        document = self.root / inventory.DOCUMENT
        document.parent.mkdir(parents=True, exist_ok=True)
        document.write_text('stale\n')
        command = [sys.executable, '-I', str(ROOT / 'scripts/check_data_inventory.py'), '--root', str(self.root)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('documentation is stale', result.stderr)
        self.assertEqual(document.read_text(), 'stale\n')
        result = subprocess.run(command + ['--write'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(document.read_text(), inventory.render(self.data))


if __name__ == '__main__':
    unittest.main()
