"""Offline edition gates and adverse conditions in disposable storage."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'tests')]
from map13_tile import archive
import maps
from validate_map14 import candidate, replay, check_views
from offline_kit.map_packages import _stage_downloaded_pmtiles_import


class EditionRehearsal(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root/'input.pmtiles'
        self.path.write_bytes(archive())
        self.item, self.bounds, self.zoom, self.layers = candidate('fixture')
        self.render = dict(scenario='pass', synthetic=True, sha256=self.item['sha256'],
                           run_date='2026-12-08', renderer='protomaps', regional_reads=1,
                           browser_version='fixture', test_version='fixture', rendered=True,
                           external_requests=0, ui_build_sha256='1'*64)

    def check(self, stage=None, **options):
        before = self.path.read_bytes()
        with patch('socket.socket', side_effect=AssertionError('no network')):
            result = replay(self.item, self.path, self.bounds, self.zoom, self.layers,
                            self.render, synthetic=True, scratch=self.root, **options)
        self.assertEqual(result.get('failed_stage'), stage, result)
        self.assertEqual(result['automation'], 'blocked' if stage else 'passed')
        self.assertFalse(result['publication_authorized'])
        self.assertEqual(result['manual_review'], 'pending')
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.root.iterdir()), [self.path])
        return result

    def test_reproducible_and_separate_approval(self):
        report = self.check()
        self.assertEqual(report, self.check())
        self.assertEqual(report['disk']['observed_payload_bytes'], 2*len(archive()))
        self.assertNotIn(str(self.root), json.dumps(report))

    def test_digest_length_bounds_and_required_layer(self):
        self.path.write_bytes(archive()[:-1])
        self.assertIn('length', self.check('transfer')['reason'])
        self.path.write_bytes(archive()[:-1]+b'x')
        self.assertIn('checksum', self.check('transfer')['reason'])
        self.path.write_bytes(archive())
        self.bounds[0] = 1
        self.assertIn('coverage', self.check('tiles')['reason'])
        self.bounds[0] = -180
        self.layers.append('roads')
        self.assertIn('layer', self.check('tiles')['reason'].lower())

    def test_render_rejections(self):
        original = self.render
        for change in [dict(rendered=False), dict(external_requests=1), dict(regional_reads=0),
                       dict(sha256='0'*64), dict(synthetic=False), dict(ui_build_sha256=''),
                       dict(renderer='shortbread'), dict(scenario='blank')]:
            with self.subTest(change=change):
                self.render = dict(original, **change)
                self.check('render')
        self.render = None
        self.check('render')

    def test_missing_blank_external_or_misplaced_detail_views(self):
        probe = dict(zoom=8, rendered=True, regional_reads=1, external_requests=0,
                     viewport_bounds=[-180,0,-179,1])
        good = dict(viewport_bounds=self.bounds, zoom=3, city=probe, edge=probe)
        check_views(good, self.bounds)
        for change in (dict(zoom=3), dict(rendered=False), dict(external_requests=1),
                       dict(viewport_bounds=[1,1,2,2]), dict(regional_reads=0)):
            with self.assertRaises(ValueError):
                check_views(dict(good, edge=dict(probe, **change)), self.bounds)

    def test_low_space_at_each_boundary(self):
        for n, name in enumerate(['transfer','import','install','tiles','render']):
            # Additional checks occur inside the real download and import routines.
            calls = [0,2,4,5,6][n]
            with self.subTest(stage=name), patch('shutil.disk_usage', side_effect=
                    [SimpleNamespace(free=10**9)]*calls + [SimpleNamespace(free=0)]):
                self.assertIn('space', self.check(name)['reason'])

    def test_cancel_during_stream(self):
        cancel = threading.Event()
        self.assertIn('Cancelled', self.check('transfer', cancel=cancel,
                      progress=lambda *_: cancel.set())['reason'])

    def test_interrupted_converter_preserves_previous_edition(self):
        source = self.root/'source.osm.pbf'
        source.write_bytes(b'raw')
        target = self.root/'local.gpkg'
        target.write_bytes(b'previous')
        def interrupt(command, **kwargs):
            Path(command[-2]).write_bytes(b'incomplete')
            raise subprocess.CalledProcessError(1, 'fixture')
        with patch.object(maps, 'QGIS_OGR', source), patch.object(maps.subprocess, 'run', interrupt):
            with self.assertRaises(subprocess.CalledProcessError):
                maps.convert(source, target)
        self.assertEqual(target.read_bytes(), b'previous')
        self.assertEqual(source.read_bytes(), b'raw')
        self.assertFalse(list(self.root.glob('*.part.gpkg')))

    def test_zip_rejects_changed_inner_bytes_before_manifest_and_removes_partial(self):
        member = 'region/data.pmtiles'
        data = archive().ljust(1200, b'\x00')
        md5 = hashlib.md5(data).hexdigest()
        with zipfile.ZipFile(self.path,'w') as z:
            z.writestr(member, data)
            z.writestr('region/CHECKSUM.txt', md5+'  data.pmtiles')
        self.item.update(format='pmtiles-shortbread-zip', installer_profile='pmtiles-v3-shortbread-zip',
                         renderer_profile='shortbread', inner_bytes=len(data), inner_md5=md5,
                         archive_member=member, inner_sha256='0'*64, bytes=self.path.stat().st_size,
                         max_bytes=self.path.stat().st_size, sha256=hashlib.sha256(self.path.read_bytes()).hexdigest())
        def inspect_cleanup(root, item, provider):
            try:
                return _stage_downloaded_pmtiles_import(root, item, provider)
            finally:
                self.assertFalse((root/'maps/imports'/item['id']).exists())
        with patch('validate_map14._stage_downloaded_pmtiles_import', inspect_cleanup):
            self.assertIn('checksum', self.check('import')['reason'])
