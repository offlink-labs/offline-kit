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
