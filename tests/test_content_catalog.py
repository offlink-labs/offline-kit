"""Catalog contract and migration tests; all writes use temporary directories."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from offline_kit import content_catalog as catalog
from offline_kit.content_manifest_legacy import normalize, load_manifest

FIXTURES = ROOT / 'tests/fixtures/content'


def fixture(name='multi-document-v3.json'):
    return json.loads((FIXTURES / name).read_text())


def legacy_projection(value):
    """Independently reconstruct every old source field to detect migration loss."""
    packs = []
    for p in value['packs']:
        packs.append({'id':p['legacy_pack_id'], 'description':p['description'],
                      **{k:p[k] for k in ('manual_url','hide_when_content_at') if k in p}})
    docs = {d['legacy_source_id']:d for d in value['documents']}
    sources = []
    for a in value['assets']:
        legacy = a['legacy']; d = docs[legacy['source_id']]
        source = {'id':legacy['source_id'], 'pack':legacy['pack_id'], 'destination':legacy['destination'],
                  'license':d['rights']['license'], **{k:a[k] for k in ('connector','source_url','format','max_bytes','refresh_days')}}
        for k in ('source_page','published_at','verified_at','notice'):
            if d[k] is not None: source[k] = d[k]
        for k in ('version','edition'):
            if k in legacy: source[k] = legacy[k]
        for k in ('estimated_bytes','index_policy','enabled_by_default'):
            if k in a: source[k] = a[k]
        if a['publisher_checksum']: source['publisher_sha256'] = a['publisher_checksum']['sha256']
        if a['sha256']: source['reviewed_sha256'] = a['sha256']
        sources.append(source)
    return {'schema_version':2,'packs':packs,'sources':sources}


class CatalogTests(unittest.TestCase):
    def test_all_fixtures_load_offline_without_mutation(self):
        for path in FIXTURES.glob('*.json'):
            before = path.read_bytes()
            with self.subTest(path=path.name), patch('socket.socket', side_effect=AssertionError('network')):
                self.assertEqual(catalog.load_catalog(path)['schema_version'], 3)
                self.assertEqual(path.read_bytes(), before)

    def test_migration_is_deterministic_and_preserves_legacy_plans(self):
        inputs = [fixture('legacy-v1.json'), fixture('legacy-v2.json'),
                  json.loads((ROOT/'config/library-packs.json').read_text())]
        for old in inputs:
            before = copy.deepcopy(old)
            first = catalog.migrate_catalog(old)
            self.assertEqual(first, catalog.migrate_catalog(old))
            self.assertEqual(old, before)
            self.assertEqual(legacy_projection(first), normalize(old))
            for document in first['documents']:
                self.assertEqual(document['credits'], [])
                self.assertIsNone(document['rights']['attribution'])
                self.assertEqual(document['rights']['review_status'], 'unreviewed')
            pins = {source['id']: source.get('reviewed_sha256') for source in normalize(old)['sources']}
            for asset in first['assets']:
                self.assertIsNone(asset['bytes'])
                self.assertEqual(asset['sha256'], pins[asset['id']])
        self.assertEqual(catalog.migrate_catalog(fixture('legacy-v2.json')), fixture('migrated-v3.json'))

    def test_v3_loader_returns_independent_data(self):
        original = fixture(); result = catalog.migrate_catalog(original)
        result['documents'][0]['title'] = 'changed'
        self.assertNotEqual(result, original)

    def test_shared_documents_alternatives_and_archive_members(self):
        value = catalog.validate_catalog(fixture())
        self.assertEqual(len(value['documents']), 3)
        self.assertEqual(len(value['assets']), 3)
        self.assertEqual(len(value['packs'][0]['documents']), 3)
        self.assertEqual(len(value['packs'][1]['documents']), 2)
        self.assertEqual(len(value['documents'][0]['representations']), 2)
        self.assertEqual(value['documents'][1]['representations'][0]['asset_id'],
                         value['documents'][2]['representations'][0]['asset_id'])

    def reject(self, mutate, message=None):
        value = fixture(); mutate(value)
        with self.assertRaisesRegex(catalog.CatalogError, message or '.'):
            catalog.validate_catalog(value)

    def test_rejects_schema_versions_types_unknown_fields_and_compatibility(self):
        for key, value in [('schema_version',4),('schema_version',True),('schema_version',3.0),('unexpected',1)]:
            self.reject(lambda c: c.update({key:value}))
        self.reject(lambda c: c['release'].update(min_reader_version=2), 'newer')
        self.reject(lambda c: c['release'].update(min_reader_version=True))
        self.reject(lambda c: c['documents'][0].pop('rights'), 'missing')

    def test_dangling_and_duplicate_identities(self):
        self.reject(lambda c: c['packs'][0]['documents'][0].update(document_id='missing'), 'dangling')
        self.reject(lambda c: c['documents'][0]['representations'][0].update(version='missing'), 'dangling')
        self.reject(lambda c: c['assets'].append(copy.deepcopy(c['assets'][0])), 'duplicate')
        self.reject(lambda c: c['packs'][0]['documents'].append(dict(c['packs'][0]['documents'][0], required=False)), 'duplicate')
        self.reject(lambda c: c['documents'][0]['representations'].append(dict(c['documents'][0]['representations'][0], role='part')), 'duplicate')

    def test_multiple_editions_are_allowed_but_not_in_same_pack(self):
        value = fixture(); older = copy.deepcopy(value['documents'][0]); older['edition']='older'
        value['documents'].append(older); catalog.validate_catalog(value)
        value['packs'][0]['documents'].append({'document_id':'guide','edition':'older','required':False})
        with self.assertRaisesRegex(catalog.CatalogError,'conflicting'):
            catalog.validate_catalog(value)

    def test_unsafe_archive_locators_and_wrong_formats(self):
        for member in ('../escape','/absolute','a//b','a/./b','a\\b','%2e%2e/a','C:/a','a\x00b'):
            with self.subTest(member=member):
                self.reject(lambda c:c['documents'][1]['representations'][0].update(member=member),'unsafe')
        self.reject(lambda c:c['documents'][0]['representations'][0].update(member='index.html'),'ZIP')
        self.reject(lambda c:c['documents'][0]['representations'][0].update(format='html'),'format')

    def test_unsafe_legacy_destinations_and_conflicts(self):
        for destination in ('knowledge/a/../b','knowledge//a','knowledge/a\\b','/tmp/a','projects/a'):
            value = fixture('migrated-v3.json');value['assets'][0]['legacy']['destination']=destination
            with self.assertRaises(catalog.CatalogError): catalog.validate_catalog(value)
        value = fixture('migrated-v3.json'); other=copy.deepcopy(value['assets'][0]);other['version']='other';value['assets'].append(other)
        with self.assertRaisesRegex(catalog.CatalogError,'duplicate legacy destination'): catalog.validate_catalog(value)

    def test_url_and_date_validation(self):
        for url in ('http://example.invalid/a','https://user:pass@example.invalid/a','https://example.invalid:99999/a','https://example.invalid/a\nb','https://example.invalid/a#fragment'):
            self.reject(lambda c:c['assets'][0].update(source_url=url))
        for date in ('2026-02-31T00:00:00Z','2026-02-01','2026-02-01T00:00:00','2026-02-01T00:00:00+01:99'):
            self.reject(lambda c:c['documents'][0].update(verified_at=date))
        self.reject(lambda c:c['documents'][0].update(published_at='2027-01-01T00:00:00Z'),'after')

    def test_published_integrity_and_credit_requirements(self):
        self.reject(lambda c:c['assets'][0].update(bytes=None),'exact bytes')
        self.reject(lambda c:c['assets'][0].update(sha256=None),'SHA-256')
        self.reject(lambda c:c['assets'][0].update(bytes=1001),'cap')
        self.reject(lambda c:c['assets'][0].update(estimated_bytes=1001),'cap')
        self.reject(lambda c:c['assets'][0].update(publisher_checksum={'sha256':'b'*64,'evidence':'test'}),'conflicts')
        self.reject(lambda c:c['assets'][0].update(publisher_checksum={'sha256':'a'*64,'evidence':None}),'evidence')
        self.reject(lambda c:c['documents'][0]['rights'].update(attribution=None),'attribution')
        self.reject(lambda c:c['documents'][0]['rights'].update(review_evidence=None),'evidence')
        self.reject(lambda c:c['documents'][0].update(summary='unsupported summary'),'origin')

    def test_mirrors_require_explicit_rights_for_every_member(self):
        value=fixture();value['assets'][2]['mirrors']=[{'url':'https://mirror.invalid/archive.zip','review_evidence':'fixture'}]
        catalog.validate_catalog(value)
        value['documents'][2]['rights']['redistribution']='unknown'
        with self.assertRaisesRegex(catalog.CatalogError,'redistribution'): catalog.validate_catalog(value)
        self.reject(lambda c:(c['assets'][0].update(download_url='https://mirror.invalid/a'), c['documents'][0]['rights'].update(redistribution='prohibited')),'redistribution')

    def test_publishing_migrated_catalog_requires_review(self):
        value=fixture('migrated-v3.json');value['release']['status']='published'
        with self.assertRaises(catalog.CatalogError): catalog.validate_catalog(value)

    def test_kiwix_policy_is_preserved_and_required(self):
        value=json.loads((ROOT/'config/library-packs.json').read_text())
        migrated=catalog.migrate_catalog(value)
        zim=next(a for a in migrated['assets'] if a['connector']=='kiwix_zim')
        self.assertFalse(zim['enabled_by_default'])
        zim['index_policy']='text'
        with self.assertRaisesRegex(catalog.CatalogError,'Kiwix'): catalog.validate_catalog(migrated)

    def test_rejects_malformed_duplicate_oversized_and_deep_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'input.json'
            for raw in (b'{bad',b'\xff',b'{"schema_version":2,"schema_version":3}',b'['*1000+b']'*1000,b' '* (catalog.MAX_BYTES+1)):
                path.write_bytes(raw)
                with self.assertRaises(catalog.CatalogError): catalog.load_catalog(path)
        deep=[]; cursor=deep
        for _ in range(30): cursor.append([]);cursor=cursor[0]
        with self.assertRaisesRegex(catalog.CatalogError,'nesting'): catalog.validate_catalog(deep)

    def test_cli_preview_validate_and_safe_output(self):
        cli=[sys.executable,str(ROOT/'scripts/manifest.py')]
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source.json'; source.write_text(json.dumps(fixture('legacy-v2.json')))
            before=source.read_bytes();target=Path(tmp)/'v3.json'
            command=cli+['migrate','--input',str(source),'--target-version','3']
            preview=subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(preview.returncode,0,preview.stderr)
            self.assertEqual(json.loads(preview.stdout),fixture('migrated-v3.json'))
            self.assertEqual(source.read_bytes(),before)
            written=subprocess.run(command+['--output',str(target)],capture_output=True,text=True)
            self.assertEqual(written.returncode,0,written.stderr)
            self.assertEqual(subprocess.run(cli+['validate','--input',str(target)],capture_output=True).returncode,0)
            self.assertNotEqual(subprocess.run(command+['--output',str(target)],capture_output=True).returncode,0)
            self.assertNotEqual(subprocess.run(command+['--output',str(source)],capture_output=True).returncode,0)
            backed=subprocess.run(command+['--output',str(source),'--backup'],capture_output=True,text=True)
            self.assertEqual(backed.returncode,0,backed.stderr)
            self.assertEqual(Path(str(source)+'.v2.bak').read_bytes(),before)
            self.assertEqual(catalog.load_catalog(source),fixture('migrated-v3.json'))

    def test_existing_runtime_loader_stays_v2(self):
        self.assertEqual(load_manifest(ROOT/'config/library-packs.json')['schema_version'],2)
        with self.assertRaisesRegex(ValueError,'Unsupported'):
            load_manifest(FIXTURES/'multi-document-v3.json')

    def test_unattributed_assets_are_rejected(self):
        self.reject(lambda c:c['assets'].append(dict(c['assets'][0], id='orphan')), 'attributed')

    def test_schema_accepts_fixtures_with_independent_validator(self):
        # Development cross-check only; runtime needs no third-party dependencies.
        try:
            from jsonschema import Draft202012Validator, FormatChecker
        except ImportError:
            self.skipTest('optional development jsonschema package is unavailable')
        schema=json.loads(catalog.SCHEMA_PATH.read_text())
        Draft202012Validator.check_schema(schema)
        validator=Draft202012Validator(schema, format_checker=FormatChecker())
        for path in FIXTURES.glob('*.json'):
            value=catalog.load_catalog(path)
            self.assertEqual(list(validator.iter_errors(value)), [])

    def test_migration_refuses_existing_backup_and_symlink_output(self):
        cli=[sys.executable,str(ROOT/'scripts/manifest.py'),'migrate','--target-version','3']
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'input.json';path.write_text(json.dumps(fixture('legacy-v2.json')))
            before=path.read_bytes();backup=Path(str(path)+'.v2.bak');backup.write_text('keep')
            result=subprocess.run(cli+['--input',str(path),'--output',str(path),'--backup'],capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(backup.read_text(),'keep');self.assertEqual(path.read_bytes(),before)
            alias=Path(tmp)/'alias.json';alias.symlink_to(path)
            result=subprocess.run(cli+['--input',str(path),'--output',str(alias),'--backup'],capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(path.read_bytes(),before)


if __name__ == '__main__': unittest.main()
