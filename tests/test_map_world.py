"""Cutouts and installation use a synthetic, deduplicated planet with no live calls."""
import datetime
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from map13_tile import archive
from offline_kit.maps import world
from offline_kit.maps.world_api import save
from offline_kit.map_packages import RegionPackages, register_region_packages
from offline_kit.maps.admission import MapJobAdmission

BOX = [-9.15, 38.70, -9.14, 38.72]


class Sample:
    day = datetime.date(2026, 12, 9)
    url = 'https://build.protomaps.com/20261209.pmtiles'
    etag = '"sample"'

    def __init__(self):
        original = archive()
        self.tile = gzip.compress(original[struct.unpack_from('<Q', original, 56)[0]:])
        self.index = b'\x01\x00' + world.varint((4**16-1)//3) + world.varint(len(self.tile)) + b'\x01'
        self.meta = json.dumps({'vector_layers': [{'id': name} for name in
                                                 ('earth', 'roads', 'places', 'water')]}).encode()
        self.header = bytearray(original[:127])
        self.header[97:102] = bytes([2, 2, 1, 0, 15])
        struct.pack_into('<8Q', self.header, 8, 127, 50, 177, 100, 277, 0, 277, len(self.tile))
        self.total = 277 + len(self.tile)

    def section(self, offset, size):
        return self.index if offset == 127 else self.meta

    def read(self, offset, size):
        return self.tile


class WorldTests(unittest.TestCase):
    def test_hilbert(self):
        self.assertEqual([world.tile_id(1, x, y) for x, y in [(0,0),(0,1),(1,1),(1,0)]], [1,2,3,4])
        for z in range(5):
            self.assertEqual(sorted(world.tile_id(z,x,y) for x in range(2**z) for y in range(2**z)),
                             list(range((4**z-1)//3, (4**(z+1)-1)//3)))

    def test_bounds_before_network(self):
        for box in (None, [1,2,3], [170,0,-170,1], [-1,-86,0,0], [0,0,True,1],
                    [-180,-80,180,80], [0,0,float('nan'),2], [1,1,1,1]):
            with self.assertRaises(ValueError):
                world.plan(box, 15, lambda: self.fail('unexpected network'))

    def test_deduplication(self):
        item = world.plan(BOX, 15, Sample)
        self.assertEqual(len(item['ranges']), 1)
        output = io.BytesIO()
        digest = world.extract(item, output, lambda: False, lambda n: None)
        self.assertEqual(hashlib.sha256(output.getvalue()).hexdigest(), digest)
        self.assertEqual(item['size'], len(output.getvalue()))
        self.assertEqual(struct.unpack_from('<Q', output.getvalue(), 88)[0], 1)

    def test_refuse_mixed_edition_and_full_responses(self):
        class Reply(io.BytesIO):
            status = 206
            url = Sample.url
            headers = {'Content-Range':'bytes 0-126/500', 'ETag':'"first"'}
        with patch.object(world, 'open_https', side_effect=lambda *a, **k: Reply(bytes(127))):
            src = world.Planet(Sample.day)
            Reply.headers['ETag'] = '"other"'
            with self.assertRaises(ValueError):
                src.read(0,127)
            Reply.status = 200
            with self.assertRaises(ValueError):
                world.Planet(Sample.day)

    def test_interrupted_or_unsafe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'maps').mkdir()
            manager=RegionPackages(root, [])
            flag=threading.Event()
            flag.set()
            with self.assertRaises(ValueError):
                save(manager, world.plan(BOX, 13, Sample), 'Test', {}, flag)
            self.assertEqual(list((root/'maps/imports').iterdir()), [])
            (root/'maps/imports').rmdir()
            (root/'maps/imports').symlink_to(root)
            with self.assertRaises(OSError):
                save(manager, world.plan(BOX, 13, Sample), 'Test', {}, flag)
            self.assertEqual(list(root.glob('area-*')), [])

    def test_explicit_estimate_install_and_replay(self):
        def require(request):
            if request.headers.get('X-Test')!='yes':
                raise HTTPException(403)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'maps').mkdir()
            app=FastAPI()
            register_region_packages(app, root, require_write=require, admission=MapJobAdmission())
            client=TestClient(app)
            base='/api/maps/custom/'
            params=dict(consent=True, bounds=BOX, zoom=13)
            self.assertEqual(client.post(base+'estimate', json=params).status_code,403)
            client.headers['X-Test']='yes'
            self.assertEqual(client.post(base+'estimate', json={}).status_code,400)
            with patch('offline_kit.maps.world_api.plan', side_effect=lambda b,z: world.plan(b,z,Sample)):
                offer=client.post(base+'estimate',json=params).json()
            body=dict(name='Test place', token=offer['token'])
            self.assertEqual(client.post(base+'download',json=body).status_code,400)
            body['consent']=True
            self.assertEqual(client.post(base+'download',json=body).status_code,202)
            for _ in range(100):
                job=client.get(base+'status').json()
                if job['state'] in ('Installed','Stopped'):
                    break
                time.sleep(.02)
            self.assertEqual(job['state'],'Installed',job)
            self.assertEqual(client.post(base+'download',json=body).status_code,409)
            self.assertTrue(RegionPackages(root, []).listing()['packages'][0]['installed'])
