"""Provisioning must be explicit, verifiable and preserve an existing package."""
import importlib.util
import json
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('prepare_map',Path(__file__).resolve().parents[1]/'scripts/prepare_map_overview.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class PrepareMapTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve();self.data=b'fixture'
        self.config=self.root/'config.json'
        self.config.write_text(json.dumps({'source_url':'https://example.invalid','assets':{'world.pmtiles':{'bytes':7,'sha256':hashlib.sha256(self.data).hexdigest()}}}))
        self.patch=patch.object(module,'CONFIG',self.config);self.patch.start();self.addCleanup(self.patch.stop)
    def test_plan_has_no_writes_or_network(self):
        with patch.object(module.subprocess,'run') as run,patch.object(module.urllib.request,'urlopen') as network:
            module.prepare(self.root,Path('pmtiles'))
            self.assertFalse((self.root/'maps').exists());run.assert_not_called();network.assert_not_called()
    def test_verified_repeat_skips_network(self):
        folder=self.root/'maps/packages/global-overview';folder.mkdir(parents=True);(folder/'world.pmtiles').write_bytes(self.data)
        with patch.object(module.subprocess,'run') as run,patch.object(module.urllib.request,'urlopen') as network:
            module.prepare(self.root,Path('pmtiles'),True);run.assert_not_called();network.assert_not_called()
    def test_bad_existing_content_preserved(self):
        folder=self.root/'maps/packages/global-overview';folder.mkdir(parents=True);p=folder/'world.pmtiles';p.write_bytes(b'wrong')
        with self.assertRaises(ValueError):module.prepare(self.root,Path('pmtiles'),True)
        self.assertEqual(p.read_bytes(),b'wrong')
    def test_directory_symlink_rejected(self):
        (self.root/'other').mkdir();(self.root/'maps').symlink_to(self.root/'other')
        with self.assertRaises(ValueError):module.prepare(self.root,Path('pmtiles'),True)
    def test_download_failure_keeps_destination_absent(self):
        with patch.object(module.subprocess,'run',side_effect=OSError('unavailable')):
            with self.assertRaises(OSError):module.prepare(self.root,Path('missing'),True)
        self.assertFalse((self.root/'maps/packages/global-overview').exists())
        self.assertEqual(list((self.root/'maps/staging').iterdir()),[])
