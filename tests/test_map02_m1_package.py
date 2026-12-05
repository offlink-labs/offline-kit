"""Safety checks for the offline M1 package runner; no physical settings changed."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import run_map02_m1_acceptance as runner


class M1PackageTests(unittest.TestCase):
    def test_network_gate_fails_closed(self):
        good={'activeNonLoopbackInterfaces':[], 'defaultRouteInterface':None,
              'wifiPower':[{'power':'Wi-Fi Power (en0): Off'}]}
        self.assertTrue(runner.offline(good))
        for key,value in [('activeNonLoopbackInterfaces',['en0']),('defaultRouteInterface','utun0'),
                          ('wifiPower',[]),('wifiPower',[{'power':'unavailable'}]),
                          ('wifiPower',[{'power':'Wi-Fi Power (en0): On'}])]:
            with self.subTest(key=key,value=value):
                self.assertFalse(runner.offline(dict(good,**{key:value})))

    def test_missing_memory_evidence_is_not_zero_usage(self):
        with mock.patch.object(runner,'optional_command',return_value='unavailable'):
            value=runner.sample()
        self.assertIsNone(value['swap_used_bytes'])
        self.assertIsNone(value['pressure_level'])

    def test_bundle_tamper_rejected_before_runtime_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'asset').write_bytes(b'changed')
            (root/'bundle-manifest.json').write_text(json.dumps({'files':{'asset':hashlib.sha256(b'original').hexdigest()}}))
            with mock.patch.object(runner,'ROOT',root),mock.patch.object(runner.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'checksum mismatch'):runner.verify_bundle()
                run.assert_not_called()

    def test_manifest_path_escape_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'bundle-manifest.json').write_text(json.dumps({'files':{'../escape':'unused'}}))
            with mock.patch.object(runner,'ROOT',root):
                with self.assertRaisesRegex(ValueError,'Unsafe manifest'):runner.verify_bundle()
