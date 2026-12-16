"""The map notice exception permits only the trusted source bytes."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import verify_alpha_rc as verifier


class MapNoticeReleaseTests(unittest.TestCase):
    def verify(self, change=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            notice = b'Synthetic ODbL notice'
            gazetteer_path = 'maps/packages/gazetteer/natural-earth-5.1.2-5.1.1/places.sqlite'
            entries = {
                'config/map-viewer.json': b'{"assets":{}}',
                'config/map-gazetteer.json': json.dumps({'path':gazetteer_path,
                    'bytes':4,'sha256':hashlib.sha256(b'data').hexdigest()}).encode(),
                'resources/maps/DATA_NOTICE.md': notice,
                'maps/packages/global-overview/NOTICE.md': notice,
                gazetteer_path: b'data', 'LICENSE': b'Synthetic license',
                'bootstrap.sh': b'#!/bin/sh\n',
                'scripts/serve_ui_offline.sh': b'#!/bin/sh\n',
                'scripts/onboarding_storage.sh': b'#!/bin/sh\n',
                'docs/manual/reference-files.txt': b'',
                'config/release-dependencies.json': b'{}',
            }
            for name in ('config/map-viewer.json','config/map-gazetteer.json','resources/maps/DATA_NOTICE.md'):
                path = root/name
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(entries[name])
            if change:
                change(entries)
            archive = root/'fixture.tar.gz'
            with tarfile.open(archive,'w:gz') as bundle:
                for name, data in entries.items():
                    info = tarfile.TarInfo('offline-kit/'+name)
                    info.size = len(data)
                    bundle.addfile(info,io.BytesIO(data))
            output = root/'output'; output.mkdir()
            with mock.patch.object(verifier.check_release,'ROOT',root), \
                 mock.patch.object(verifier.check_release,'LICENSE_SHA256',hashlib.sha256(b'Synthetic license').hexdigest()):
                return verifier.verify(archive,output,required=set(),source_commit='a'*40)

    def test_worldcover_credit_survives_in_overview_metadata_and_notices(self):
        root = Path(__file__).resolve().parents[1]
        credit = ('© ESA WorldCover project 2020 / Contains modified Copernicus Sentinel '
                  'data (2020) processed by ESA WorldCover consortium.')
        manifest = json.loads((root / 'config/map-viewer.json').read_text())
        self.assertIn(credit, manifest['attribution'])
        self.assertIn('ESA WorldCover 2020 v100 CC BY 4.0', manifest['license'])
        for name in ('resources/maps/DATA_NOTICE.md', 'THIRD_PARTY_NOTICES.md'):
            with self.subTest(name=name):
                notice = (root / name).read_text()
                self.assertIn(credit, notice)
                self.assertIn('https://doi.org/10.5281/zenodo.5571936', notice)
                self.assertIn('https://creativecommons.org/licenses/by/4.0/', notice)
                self.assertIn('https://opendatacommons.org/licenses/odbl/1-0/', notice)

    def test_exact_notice_is_accepted(self):
        self.verify()

    def test_substituted_notice_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'Incorrect overview asset'):
            self.verify(lambda entries: entries.update({'maps/packages/global-overview/NOTICE.md':b'private fixture'}))

    def test_missing_notice_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'Missing release files'):
            self.verify(lambda entries: entries.pop('maps/packages/global-overview/NOTICE.md'))

    def test_unlisted_map_data_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'Private-data archive member'):
            self.verify(lambda entries: entries.update({'maps/private-note.txt':b'private fixture'}))
