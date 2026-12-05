"""Regional GeoPackage rendering against disposable, synthetic SSD files."""
from pathlib import Path
import sqlite3
import json
import struct
from contextlib import closing
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from fastapi.testclient import TestClient
from offline_kit.web import create_app
from offline_kit.regional_maps import geometry, LAYERS


def point(x=0, y=0):
    return b'GP\x00\x01' + struct.pack('<i', 4326) + struct.pack('<BIdd', 1, 1, x, y)


class GeometryTests(unittest.TestCase):
    def test_midpoint_ownership_equivalence(self):
        # Include midpoints outside the viewport and exactly on every boundary.
        for west,east in [(-180,180),(-84.5,-84.3),(0,.001)]:
            middle=(west+east)/2
            for value in [west-1,west,middle-1e-10,middle,middle+1e-10,east,east+1]:
                clipped=min(max(value,west),east)
                self.assertEqual(west<=clipped<middle,value<middle)
                self.assertEqual(middle<=clipped<=east,value>=middle)

    def test_point_and_line(self):
        self.assertEqual(geometry(point())[0], {'type':'Point','coordinates':[0, 0]})
        line = point()[:8] + struct.pack('<BII4d', 1, 2, 2, 0, 0, 1, 1)
        self.assertEqual(geometry(line)[1], 2)
        self.assertEqual(geometry(line)[0]['type'], 'LineString')

    def test_big_endian_and_polygon(self):
        ring = [(0,0),(1,0),(1,1),(0,0)]
        blob = b'GP\x00\x00' + struct.pack('>i',4326) + struct.pack('>BIII',0,3,1,4)
        blob += b''.join(struct.pack('>dd',*p) for p in ring)
        self.assertEqual(geometry(blob)[0]['type'], 'Polygon')
        self.assertEqual(geometry(blob)[1], 4)

    def test_malformed_and_resource_limits(self):
        for blob in [b'', point()[:-1], point()+b'x', point(float('nan')), point(181),
                     point()[:8]+struct.pack('<BII',1,2,1000000),
                     b'GP\x00\x21'+point()[4:], point()[:4]+struct.pack('<i',3857)+point()[8:]]:
            with self.subTest(blob=blob[:20]), self.assertRaises(ValueError):
                geometry(blob)


class RegionalMapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.file = self.root/'maps/derived/es-valencia-latest.gpkg'
        self.file.parent.mkdir(parents=True)
        with closing(sqlite3.connect(self.file)) as c, c:
            c.executescript('''CREATE TABLE gpkg_geometry_columns(table_name TEXT,column_name TEXT,srs_id INTEGER);
                CREATE TABLE gpkg_contents(table_name TEXT,min_x REAL,min_y REAL,max_x REAL,max_y REAL);''')
            for table, fields in LAYERS.items():
                c.execute(f'CREATE TABLE {table}(fid INTEGER PRIMARY KEY,geom BLOB,name TEXT,{",".join(f+" TEXT" for f in fields)})')
                c.execute(f'CREATE VIRTUAL TABLE rtree_{table}_geom USING rtree(id,minx,maxx,miny,maxy)')
                c.execute('INSERT INTO gpkg_geometry_columns VALUES(?,?,?)', (table,'geom',4326))
                c.execute('INSERT INTO gpkg_contents VALUES(?,?,?,?,?)', (table,-1,-1,1,1))
            c.execute('INSERT INTO points VALUES(?,?,?,?,?,?)', (1,point(),'<script>fixture</script>','city',None,None))
            c.execute('INSERT INTO rtree_points_geom VALUES(1,0,0,0,0)')
            c.execute('INSERT INTO points VALUES(?,?,?,?,?,?)', (2,point(1,1),'Outside',None,None,None))
            c.execute('INSERT INTO rtree_points_geom VALUES(2,1,1,1,1)')
        self.client = TestClient(create_app(self.root, login_password='fixture-only'),
            base_url='http://127.0.0.1', headers={'Authorization':'Basic a2l0OmZpeHR1cmUtb25seQ=='})
        self.url = '/api/maps/regions/es-valencia'
        self.bounds = {'west':-.1,'south':-.1,'east':.1,'north':.1}

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def test_shared_optimizations_cover_every_configured_region(self):
        import shutil
        from offline_kit.atlanta_tiles import PROFILES, tile_xy
        config = json.loads((Path(__file__).resolve().parents[1]/'config/map-regions.json').read_text())
        for region in config['regions']:
            with self.subTest(region=region['id']):
                source = self.root/region['derived_path']
                if source != self.file:
                    shutil.copyfile(self.file, source)
                url = '/api/maps/regions/'+region['id']+'/features'
                live = self.client.get(url, params={**self.bounds, 'zoom':16, 'prepared':'false'})
                self.assertEqual(live.status_code, 200, live.text)
                self.assertEqual(live.json()['features'][0]['id'], 'points-1')
                self.assertIn('geometry;dur=', live.headers['server-timing'])
                path, coverage = PROFILES[region['id']]
                w,s,e,n = coverage
                cx,cy = (w+e)/2,(s+n)/2
                x,y = tile_xy(cx,cy,14)
                fingerprint = source.stat()
                meta = {'coverage':coverage,'bytes':fingerprint.st_size,'mtime_ns':fingerprint.st_mtime_ns,'levels':[8,10,12,14],'schema':2}
                feature = {'id':region['id'],'type':'Feature','properties':{'layer':'points','minzoom':12},'geometry':{'type':'Point','coordinates':[cx,cy]}}
                with closing(sqlite3.connect(self.root/path)) as cache, cache:
                    cache.execute('CREATE TABLE metadata(data TEXT)')
                    cache.execute('CREATE TABLE tiles(z,x,y,data)')
                    cache.execute('INSERT INTO metadata VALUES(?)',(json.dumps(meta),))
                    cache.execute('INSERT INTO tiles VALUES(?,?,?,?)',(14,x,y,json.dumps({'features':[feature],'limited':False})))
                bounds = {'west':cx-.001,'east':cx+.001,'south':cy-.001,'north':cy+.001,'zoom':16}
                prepared = self.client.get(url,params=bounds)
                self.assertEqual(prepared.status_code,200,prepared.text)
                self.assertEqual(prepared.json()['features'][0]['id'],region['id'])
                self.assertIn('encode;dur=',prepared.headers['server-timing'])
                reused = self.client.get(url,params={**bounds,'previous':prepared.json()['tileToken']})
                self.assertTrue(reused.json()['unchanged'])
                self.assertNotIn('features',reused.json())

    def test_regional_overview_cache_and_coverage_validation(self):
        from offline_kit.atlanta_tiles import PROFILES
        path,coverage=PROFILES['es-valencia']
        fingerprint=self.file.stat()
        cache=self.root/path
        meta={'coverage':coverage,'bytes':fingerprint.st_size,'mtime_ns':fingerprint.st_mtime_ns}
        with sqlite3.connect(cache) as c:
            c.execute('CREATE TABLE metadata(data TEXT)')
            c.execute('CREATE TABLE tiles(z,x,y,data)')
            c.execute('INSERT INTO metadata VALUES(?)',(json.dumps(meta),))
        self.assertTrue(self.client.get(self.url).json()['overview_tiles'])
        w,s,e,n=coverage
        params={'west':w,'south':s,'east':e,'north':n,'zoom':10}
        response=self.client.get(self.url+'/features',params=params)
        self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(response.json()['overview'])
        with sqlite3.connect(cache) as c:
            meta['coverage']=[0,0,1,1]
            c.execute('UPDATE metadata SET data=?',(json.dumps(meta),))
        self.assertEqual(self.client.get(self.url+'/features',params=params).status_code,409)

    def test_detailed_tiles_and_outside_coverage_fallback(self):
        from offline_kit.atlanta_tiles import PROFILES, tile_xy
        path,coverage=PROFILES['es-valencia']; fingerprint=self.file.stat()
        meta={'coverage':coverage,'bytes':fingerprint.st_size,'mtime_ns':fingerprint.st_mtime_ns,'levels':[8,10,12,14]}
        w,s,e,n=coverage; cx,cy=(w+e)/2,(s+n)/2
        x,y=tile_xy(cx,cy,14)
        feature={'id':'cached','type':'Feature','properties':{'layer':'points','minzoom':14},'geometry':{'type':'Point','coordinates':[cx,cy]}}
        with sqlite3.connect(self.root/path) as c:
            c.execute('CREATE TABLE metadata(data TEXT)'); c.execute('CREATE TABLE tiles(z,x,y,data)')
            c.execute('INSERT INTO metadata VALUES(?)',(json.dumps(meta),))
            c.execute('INSERT INTO tiles VALUES(?,?,?,?)',(14,x,y,json.dumps({'features':[feature],'limited':False})))
        response=self.client.get(self.url+'/features',params={'west':cx-.001,'east':cx+.001,'south':cy-.001,'north':cy+.001,'zoom':16})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['features'][0]['id'],'cached')
        self.assertFalse(response.json()['overview'])
        reused=self.client.get(self.url+'/features',params={'west':cx-.001,'east':cx+.001,'south':cy-.001,'north':cy+.001,'zoom':16,'previous':response.json()['tileToken']})
        self.assertTrue(reused.json()['unchanged']);self.assertNotIn('features',reused.json())
        self.assertGreaterEqual(reused.json()['serverMs'],0)
        refined=self.client.get(self.url+'/features',params={**self.bounds,'zoom':16,'prepared':'false'})
        self.assertEqual(refined.status_code,200,refined.text)
        self.assertNotIn('prepared',refined.json())
        fallback=self.client.get(self.url+'/features',params={**self.bounds,'zoom':16})
        self.assertEqual(fallback.status_code,200,fallback.text)
        self.assertEqual(fallback.json()['features'][0]['id'],'points-1')

    def test_metadata_and_indexed_viewport(self):
        info = self.client.get(self.url)
        self.assertEqual(info.status_code,200)
        self.assertEqual(info.json()['name'],'Valencia, Spain')
        result = self.client.get(self.url+'/features',params=self.bounds)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(len(result.json()['features']),1)
        self.assertFalse(result.json()['limited'])
        self.assertEqual(result.json()['features'][0]['properties']['name'],'<script>fixture</script>')
        self.assertFalse(Path(str(self.file)+'-wal').exists())
        for phase in ['sql;dur=','geometry;dur=','encode;dur=']:
            self.assertIn(phase,result.headers['server-timing'])

    def test_unknown_region_bad_bounds_and_auth(self):
        self.assertEqual(self.client.get('/api/maps/regions/not-registered').status_code,404)
        for bounds in [dict(self.bounds,east=-.2),dict(self.bounds,east=1),dict(self.bounds,west='nan'),dict(self.bounds,north=100)]:
            self.assertEqual(self.client.get(self.url+'/features',params=bounds).status_code,422)
        self.client.headers.pop('Authorization')
        # The browser keeps its signed session after the Basic header is removed.
        self.assertEqual(self.client.get(self.url).status_code,200)
        self.client.cookies.clear()
        self.assertEqual(self.client.get(self.url).status_code,401)

    def test_missing_symlink_and_unsupported_database(self):
        saved = self.file.with_suffix('.saved')
        self.file.rename(saved)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.file.symlink_to(saved)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.file.unlink()
        self.file.write_bytes(b'not a database')
        self.assertEqual(self.client.get(self.url).status_code,409)

    def test_feature_limit_and_bad_geometry_report_partial(self):
        with closing(sqlite3.connect(self.file)) as c, c:
            for i in range(3,510):
                c.execute('INSERT INTO points VALUES(?,?,?,?,?,?)',(i,point(),'Place',None,None,None))
                c.execute(f'INSERT INTO rtree_points_geom VALUES({i},0,0,0,0)')
        result=self.client.get(self.url+'/features',params=self.bounds).json()
        self.assertTrue(result['limited'])
        self.assertEqual(len(result['features']),125)  # one quadrant's share
        with closing(sqlite3.connect(self.file)) as c, c:
            c.execute('DELETE FROM points WHERE fid>2')
            c.execute('DELETE FROM rtree_points_geom WHERE id>2')
            c.execute('UPDATE points SET geom=? WHERE fid=1',(b'invalid',))
        result=self.client.get(self.url+'/features',params=self.bounds).json()
        self.assertTrue(result['limited'])
        self.assertEqual(result['features'],[])

    def test_budget_is_distributed_and_zoom_reduces_points(self):
        with closing(sqlite3.connect(self.file)) as c, c:
            c.execute('DELETE FROM points')
            c.execute('DELETE FROM rtree_points_geom')
            for cell, (x,y) in enumerate(((-.05,-.05),(.05,-.05),(-.05,.05),(.05,.05))):
                for i in range(160):
                    fid = cell*160+i+1
                    c.execute('INSERT INTO points VALUES(?,?,?,?,?,?)',
                              (fid,point(x,y),'Place','city' if i==159 else None,None,None))
                    c.execute('INSERT INTO rtree_points_geom VALUES(?,?,?,?,?)',(fid,x,x,y,y))
        for zoom, expected in ((18,500),(15,128),(14,4)):
            response=self.client.get(self.url+'/features',params=dict(self.bounds,zoom=zoom))
            self.assertEqual(response.status_code,200,response.text)
            features=response.json()['features']
            self.assertEqual(len(features),expected)
            self.assertEqual(len({f['id'] for f in features}),expected)
            self.assertEqual(len({tuple(f['geometry']['coordinates']) for f in features}),4)
            self.assertEqual(sum(f['properties']['place']=='city' for f in features),4)

    def test_zoom_hides_buildings_until_close_view(self):
        with closing(sqlite3.connect(self.file)) as c, c:
            for fid, building, natural in ((1,'yes',None),(2,None,'water')):
                c.execute('INSERT INTO multipolygons VALUES(?,?,?,?,?,?)',
                          (fid,point(),'Area',building,natural,None))
                c.execute('INSERT INTO rtree_multipolygons_geom VALUES(?,0,0,0,0)',(fid,))
        for zoom, count in ((15,1),(16,2)):
            result=self.client.get(self.url+'/features',params=dict(self.bounds,zoom=zoom)).json()
            self.assertEqual(sum(f['properties']['layer']=='multipolygons' for f in result['features']),count)

    def test_remount_rejected(self):
        moved=self.root.with_name(self.root.name+'-moved')
        self.root.rename(moved)
        self.root.mkdir()
        try:
            self.assertEqual(self.client.get(self.url).status_code,503)
        finally:
            self.root.rmdir()
            moved.rename(self.root)


if __name__ == '__main__':
    unittest.main()
