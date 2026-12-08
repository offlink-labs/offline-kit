import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi import FastAPI, HTTPException

from offline_kit.content_catalog import load_catalog
from offline_kit.content_plans import build_plan
from offline_kit.translation import register_translation
from offline_kit.web import ROOT, _item_file, _root_identity


class LibraryTranslationTests(unittest.TestCase):
    def test_pack_pins_match_runtime_and_model_checks(self):
        import json
        from scripts.prepare_bergamot_runtime import DEFAULT_ARCHIVE, ARCHIVE_SHA256

        catalog = load_catalog(ROOT / 'config/library-packs.json')
        plan = build_plan(catalog, [{'id': 'translation'}])
        pins = {item['destination']: item['asset']['sha256'] for item in plan['assets']}
        expected = {DEFAULT_ARCHIVE: ARCHIVE_SHA256}
        manifest = json.loads((ROOT / 'config/bergamot-assets.json').read_text())
        for pair in manifest['pairs'].values():
            for asset in pair.values():
                expected['datasets/translation/bergamot/' + asset['file']] = asset['sha256']
        self.assertEqual(pins, expected)

    def test_direction_readiness_rechecks_missing_and_changed_files(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            digest = hashlib.sha256(b'fixture').hexdigest()
            manifest = {'pairs': {pair: {'model': {'file':pair, 'sha256':digest}} for pair in ('en-es','es-en')}}
            app = FastAPI()
            with patch('offline_kit.translation.json.loads', return_value=manifest):
                register_translation(app, root, _root_identity(root), _item_file)
            routes = {route.path:route.endpoint for route in app.routes}
            status = routes['/api/translation/status']
            engine = root / 'installers/staged/browsermt-bergamot-translator-0.4.9.tgz'
            engine.parent.mkdir(parents=True)
            model = root / 'datasets/translation/bergamot/en-es'
            model.parent.mkdir(parents=True)
            model.write_bytes(b'fixture')
            with patch('offline_kit.translation.ARCHIVE_SHA256', digest):
                self.assertFalse(any(status()['pairs'].values()))
                engine.write_bytes(b'fixture')
                self.assertEqual(status()['pairs'], {'en-es':True,'es-en':False})
                model.write_bytes(b'changed')
                self.assertFalse(status()['pairs']['en-es'])
            for path in ['/api/translation/engine/{name:path}', '/api/translation/models/{name}']:
                with self.assertRaises(HTTPException) as exc:
                    routes[path]('../config')
                self.assertEqual(exc.exception.status_code, 404)
