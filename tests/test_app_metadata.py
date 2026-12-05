"""Metadata completeness is checked offline on every regression run."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from validate_app_metadata import supported_apps, validate


class AppMetadataTests(unittest.TestCase):
    def setUp(self):
        self.metadata = json.loads((ROOT / 'config/app-metadata.json').read_text())
        self.manifests = [json.loads(p.read_text()) for p in (ROOT / 'config').glob('provisioning*.json')]

    def test_every_supported_app_and_installer_is_covered(self):
        self.assertEqual(validate(self.metadata, supported_apps(ROOT), self.manifests), [])

    def test_missing_app_license_source_and_review_are_rejected(self):
        for field in ('name', 'description', 'license', 'license_url', 'download_url', 'source_review'):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.metadata)
                del changed['apps']['kiwix'][field]
                self.assertTrue(validate(changed, {'kiwix'}, []))
        self.assertTrue(validate(self.metadata, {'new-app'}, []))

    def test_unsafe_links_and_unknown_installer_mapping_are_rejected(self):
        for url in ('http://example.com', 'javascript:alert(1)', 'https://user:secret@example.com'):
            changed = copy.deepcopy(self.metadata)
            changed['apps']['kiwix']['download_url'] = url
            self.assertTrue(validate(changed, {'kiwix'}, []))
        for key in (None, 'unknown'):
            self.assertTrue(validate(self.metadata, set(), [{'artifacts':[
                {'id':'fixture','kind':'application_installer','app_id':key}]}]))

    def test_bundled_app_does_not_require_download(self):
        self.assertIsNone(self.metadata['apps']['preview']['download_url'])
        self.assertEqual(validate(self.metadata, {'preview'}, []), [])
