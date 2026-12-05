import json
import sqlite3
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.atlanta_tiles import *

class TileTests(unittest.TestCase):
    def test_overview_uses_finer_tiles_without_loading_detail_or_exceeding_budget(self):
        c=sqlite3.connect(':memory:'); c.execute('CREATE TABLE tiles(z,x,y,data)')
        coverage=PROFILES['pt-lisbon'][1]
        x,y=tile_xy(-9.139,38.722,13)
        w,s,e,n=tile_bounds(x,y,13)
        bounds=(w+.001,s+.001,e-.001,n-.001)
        for level in (8,10,12,13,14):
            for tx,ty in tiles_for(coverage,level):
                f={'id':f'{level}-{tx}-{ty}','type':'Feature','properties':{'layer':'lines','minzoom':8},
                   'geometry':{'type':'LineString','coordinates':[[w,s],[e,n]]}}
                c.execute('INSERT INTO tiles VALUES(?,?,?,?)',(level,tx,ty,json.dumps({'features':[f],'limited':False})))
        data=read_tiles(c,bounds,12,coverage)
        self.assertTrue(data['features'])
        self.assertTrue(all(f['id'].startswith('13-') for f in data['features']))
        queries=[];c.set_trace_callback(queries.append)
        broad=read_tiles(c,coverage,12,coverage)
        self.assertLessEqual(sum('SELECT data' in q for q in queries),MAX_TILES)
        self.assertTrue(all(not f['id'].startswith('14-') for f in broad['features']))
        c.close()

    def test_selection_reuse_skips_payloads_and_invalidates_on_change(self):
        c=sqlite3.connect(':memory:');c.execute('CREATE TABLE tiles(z,x,y,data)')
        x,y=tile_xy(-84.388,33.749,14)
        w,s,e,n=tile_bounds(x,y,14)
        bounds=(w+.001,s+.001,e-.001,n-.001)
        f={'id':'road','type':'Feature','properties':{'layer':'lines','minzoom':8},'geometry':{'type':'LineString','coordinates':[[w,s],[e,n]]}}
        c.execute('INSERT INTO tiles VALUES(?,?,?,?)',(14,x,y,json.dumps({'features':[f],'limited':True})))
        first=read_tiles(c,bounds,16,version=(1,2,3))
        queries=[];c.set_trace_callback(queries.append)
        reused=read_tiles(c,bounds,16,previous=first['tileToken'],version=(1,2,3))
        self.assertTrue(reused['unchanged']);self.assertNotIn('features',reused)
        self.assertFalse(any('SELECT data' in q for q in queries))
        for version,zoom in [((1,2,4),16),((1,2,3),17)]:
            changed=read_tiles(c,bounds,zoom,previous=first['tileToken'],version=version)
            self.assertEqual(changed['features'],first['features']);self.assertNotIn('unchanged',changed)
        moved=read_tiles(c,(w+.03,s,e+.03,n),16,previous=first['tileToken'],version=(1,2,3))
        self.assertNotEqual(moved.get('tileToken'),first['tileToken'])
        bucket=read_tiles(c,bounds,16.1,version=(1,2,3),visibility_zoom=12)
        reused=read_tiles(c,bounds,16.8,version=(1,2,3),visibility_zoom=12,previous=bucket['tileToken'])
        self.assertTrue(reused['unchanged'])
        self.assertEqual(read_tiles(c,bounds,16.8)['features'],bucket['features'])
        c.close()

    def test_regional_coverage_is_not_atlanta(self):
        for region,(path,coverage) in PROFILES.items():
            with self.subTest(region=region):
                c=sqlite3.connect(':memory:');c.execute('CREATE TABLE tiles(z,x,y,data)')
                w,s,e,n=coverage
                x,y=tile_xy((w+e)/2,(s+n)/2,8)
                f={'id':region,'type':'Feature','properties':{'layer':'points','minzoom':8},'geometry':{'type':'Point','coordinates':[(w+e)/2,(s+n)/2]}}
                c.execute('INSERT INTO tiles VALUES(?,?,?,?)',(8,x,y,json.dumps({'features':[f],'limited':False})))
                self.assertEqual(len(read_tiles(c,coverage,8,coverage)['features']),1)
                self.assertEqual(read_tiles(c,(0,0,1,1),8,coverage)['features'],[])
                c.close()

    def test_pan_buffer_includes_neighbor_with_bounded_reads(self):
        c=sqlite3.connect(':memory:');c.execute('CREATE TABLE tiles(z,x,y,data)')
        x,y=tile_xy(-84.388,33.749,12)
        w,s,e,n=tile_bounds(x,y,12)
        f={'id':'neighbor','type':'Feature','properties':{'layer':'lines','minzoom':8},'geometry':{'type':'LineString','coordinates':[[e, s],[e+.001,n]]}}
        c.execute('INSERT INTO tiles VALUES(?,?,?,?)',(12,x+1,y,json.dumps({'features':[f],'limited':False})))
        queries=[];c.set_trace_callback(queries.append)
        result=read_tiles(c,(w+.001,s+.001,e-.001,n-.001),12)
        self.assertEqual([f['id'] for f in result['features']],['neighbor'])
        self.assertLessEqual(len(queries),MAX_TILES)
        c.close()

    def test_bounds_and_simplification(self):
        x,y=tile_xy(-84.388,33.749,10)
        w,s,e,n=tile_bounds(x,y,10)
        self.assertTrue(w < -84.388 < e and s < 33.749 < n)
        shape=simplified({'type':'LineString','coordinates':[[0,0],[.001,0],[.002,0],[1,1]]},.01)
        self.assertEqual(shape['coordinates'],[[0,0],[1,1]])

    def test_disk_tiles_deduplicate_filter_labels_and_respect_budget(self):
        c=sqlite3.connect(':memory:');c.execute('CREATE TABLE tiles(z,x,y,data)')
        features=[{'id':str(i),'type':'Feature','properties':{'layer':'points','minzoom':8 if i%2 else 12},'geometry':{'type':'Point','coordinates':[-84.388,33.749]}} for i in range(600)]
        payload=json.dumps({'features':features,'limited':False})
        for x,y in tiles_for(COVERAGE,8):c.execute('INSERT INTO tiles VALUES(?,?,?,?)',(8,x,y,payload))
        data=read_tiles(c,COVERAGE,8)
        self.assertEqual(len(data['features']),300)
        self.assertEqual(len({f['id'] for f in data['features']}),300)
        self.assertEqual(read_tiles(c,(0,0,1,1),8)['features'],[])
        c.close()

    def test_detailed_builder_and_legacy_fallback(self):
        import tempfile, struct
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from build_atlanta_tiles import build
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'source.gpkg'; output=Path(temp)/'tiles.sqlite'
            with sqlite3.connect(source) as c:
                for table,fields in [('lines','highway,waterway,railway'),('multipolygons','building,natural,landuse,leisure'),('points','place,other_tags')]:
                    c.execute(f'CREATE TABLE {table}(fid INTEGER,geom BLOB,name TEXT,{fields})')
                    c.execute(f'CREATE VIRTUAL TABLE rtree_{table}_geom USING rtree(id,minx,maxx,miny,maxy)')
                blob=b'GP\x00\x01'+struct.pack('<i',4326)+struct.pack('<BII4d',1,2,2,-84.388,33.749,-84.3879,33.7491)
                c.execute("INSERT INTO lines VALUES(1,?,'Local street','residential',NULL,NULL)",(blob,))
                c.execute('INSERT INTO rtree_lines_geom VALUES(1,-84.388,-84.3879,33.749,33.7491)')
            coverage=(-84.3881,33.7489,-84.3878,33.7492)
            build(source,output,coverage)
            with sqlite3.connect(output) as c:
                detail=read_tiles(c,coverage,16,coverage)
                self.assertFalse(detail['overview'])
                self.assertEqual(detail['features'][0]['properties']['highway'],'residential')
                self.assertLessEqual(max(r[0] for r in c.execute('SELECT length(data) FROM tiles')),MAX_TILE_BYTES)
                c.execute('DELETE FROM tiles WHERE z=14')
                self.assertEqual(read_tiles(c,coverage,16,coverage)['features'],[])

    def test_overview_groups_short_roads_without_dropping_names(self):
        import tempfile, struct
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from build_atlanta_tiles import build
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'source.gpkg'; output=Path(temp)/'tiles.sqlite'
            with sqlite3.connect(source) as c:
                for table,fields in [('lines','highway,waterway,railway'),('multipolygons','building,natural,landuse,leisure'),('points','place,other_tags')]:
                    c.execute(f'CREATE TABLE {table}(fid INTEGER,geom BLOB,name TEXT,{fields})')
                    c.execute(f'CREATE VIRTUAL TABLE rtree_{table}_geom USING rtree(id,minx,maxx,miny,maxy)')
                for i in range(200):
                    x=-84.388+i*.0000001
                    blob=b'GP\x00\x01'+struct.pack('<i',4326)+struct.pack('<BII4d',1,2,2,x,33.749,x+.0000001,33.749)
                    c.execute("INSERT INTO lines VALUES(?,?,'Through highway','motorway',NULL,NULL)",(i,blob))
                    c.execute('INSERT INTO rtree_lines_geom VALUES(?,?,?,?,?)',(i,x,x+.0000001,33.749,33.749))
            bounds=(-84.3881,33.7489,-84.3878,33.7492)
            build(source,output,bounds)
            with sqlite3.connect(output) as c:
                data=read_tiles(c,bounds,12,bounds)
                roads=[f for f in data['features'] if f['properties']['layer']=='lines']
                self.assertEqual(len(roads),1)
                self.assertEqual(len(roads[0]['geometry']['coordinates']),200)
                self.assertEqual(roads[0]['properties']['name'],'Through highway')
                self.assertLessEqual(vertices(roads[0]['geometry']['coordinates']),1250)

    def test_distant_coast_does_not_mask_inland_water(self):
        import tempfile, struct
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from build_atlanta_tiles import build
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'source.gpkg'; output=Path(temp)/'tiles.sqlite'
            with sqlite3.connect(source) as c:
                for table,fields in [('lines','highway,waterway,railway,other_tags'),('multipolygons','building,natural,landuse,leisure'),('points','place,other_tags')]:
                    c.execute(f'CREATE TABLE {table}(fid INTEGER,geom BLOB,name TEXT,{fields})')
                    c.execute(f'CREATE VIRTUAL TABLE rtree_{table}_geom USING rtree(id,minx,maxx,miny,maxy)')
                blob=b'GP\x00\x01'+struct.pack('<i',4326)+struct.pack('<BII4d',1,2,2,10,30,10,40)
                c.execute('INSERT INTO lines VALUES(1,?,NULL,NULL,NULL,NULL,?)',(blob,'"natural"=>"coastline"'))
                c.execute('INSERT INTO rtree_lines_geom VALUES(1,10,10,30,40)')
            bounds=(0,33.7489,.0003,33.7492)
            build(source,output,bounds)
            with sqlite3.connect(output) as c:
                for raw, in c.execute('SELECT data FROM tiles'):
                    self.assertFalse(any(f['properties'].get('coastal') for f in json.loads(raw)['features']))

    def test_large_river_survives_overview_budget_across_tiles(self):
        import tempfile, struct
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
        from build_atlanta_tiles import build
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'source.gpkg';output=Path(temp)/'tiles.sqlite'
            with sqlite3.connect(source) as c:
                for table,fields in [('lines','highway,waterway,railway'),('multipolygons','building,natural,landuse,leisure,other_tags'),('points','place,other_tags')]:
                    c.execute(f'CREATE TABLE {table}(fid INTEGER,geom BLOB,name TEXT,{fields})')
                    c.execute(f'CREATE VIRTUAL TABLE rtree_{table}_geom USING rtree(id,minx,maxx,miny,maxy)')
                ring=[[-10+i*.01,51.5] for i in range(2001)]+[[10-i*.01,51.505] for i in range(2001)]+[[-10,51.5]]
                blob=b'GP\x00\x01'+struct.pack('<i',4326)+struct.pack('<BIII',1,3,1,len(ring))+b''.join(struct.pack('<dd',*p) for p in ring)
                c.execute("INSERT INTO multipolygons VALUES(44,?,NULL,NULL,'water',NULL,NULL,?)",(blob,'"water"=>"river"'))
                c.execute('INSERT INTO rtree_multipolygons_geom VALUES(44,-10,10,51.5,51.505)')
            bounds=(-.15,51.49,-.05,51.52)
            build(source,output,bounds)
            with sqlite3.connect(output) as c:
                data=read_tiles(c,bounds,12,bounds)
                rivers=[f for f in data['features'] if f['properties'].get('natural')=='water']
                self.assertGreater(len(rivers),1)
                self.assertEqual(len({f['id'] for f in rivers}),len(rivers))
                self.assertTrue(all(vertices(f['geometry']['coordinates'])<=1250 for f in rivers))
                self.assertTrue(all(f['geometry']['type']=='MultiPolygon' for f in rivers))
