import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from scripts.update_map_catalog import ROOT, apply_update


class MapCatalogImport(unittest.TestCase):
    def test_atomic_upgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'config').mkdir()
            target = root / 'config/map-source-catalog.json'
            old = (ROOT / 'config/map-source-catalog.json').read_bytes()
            target.write_bytes(old)
            data = json.loads(old)
            source = root / 'candidate'
            def attempt(digest=None):
                source.write_text(json.dumps(data))
                apply_update(source, digest or hashlib.sha256(source.read_bytes()).hexdigest(), root)
            with self.assertRaises(ValueError):
                attempt()
            data['catalog_revision'] = str(int(data['catalog_revision']) + 1)
            with self.assertRaises(ValueError):
                attempt('0' * 64)
            item = data['artifacts'][0]
            url = item['source_url']
            item['source_url'] = 'https://example.org/maps'
            with self.assertRaises(ValueError):
                attempt()
            item['source_url'] = url
            self.assertEqual(target.read_bytes(), old)
            attempt()
            self.assertEqual(target.read_bytes(), source.read_bytes())
