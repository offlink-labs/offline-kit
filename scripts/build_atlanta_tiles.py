#!/usr/bin/env python3
"""Build bounded Atlanta overview tiles from an existing local GeoPackage, serially."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from offline_kit.atlanta_tiles import COVERAGE, LEVELS, tile_bounds, tiles_for, simplified, vertices, MAX_TILE_BYTES
from offline_kit.regional_maps import geometry
from offline_kit.tile_geometry import clip_line, coastal_land, clip_polygon


def build(source, output, coverage=COVERAGE):
    if source.is_symlink() or output.is_symlink(): raise ValueError('Symlink not allowed')
    stage=output.with_suffix('.building')
    if stage.exists(): raise ValueError('Build staging file already exists')
    source_stat=source.stat()
    with sqlite3.connect(f'file:{source}?mode=ro&immutable=1',uri=True) as src, sqlite3.connect(stage) as dst:
        src.execute('PRAGMA cache_size=-2048'); src.execute('PRAGMA mmap_size=0')
        dst.execute('PRAGMA cache_size=-2048')
        dst.execute('CREATE TABLE tiles(z INTEGER,x INTEGER,y INTEGER,data TEXT,PRIMARY KEY(z,x,y))')
        dst.execute('CREATE TABLE metadata(data TEXT)')
        has_area_tags=any(row[1]=='other_tags' for row in src.execute('PRAGMA table_info(multipolygons)'))
        has_coast_tags=any(row[1]=='other_tags' for row in src.execute('PRAGMA table_info(lines)'))
        for z in LEVELS:
            for x,y in tiles_for(coverage,z):
                w,s,e,n=tile_bounds(x,y,z)
                w,s,e,n=max(w,coverage[0]),max(s,coverage[1]),min(e,coverage[2]),min(n,coverage[3])
                features=[]; limited=False
                coast_vertices=0; coast_count=0
                if z<14 and has_coast_tags:
                    deadline=time.monotonic()+10
                    src.set_progress_handler(lambda:int(time.monotonic()>deadline),1000)
                    coast=[]; raw_vertices=0
                    for row in src.execute("SELECT CASE WHEN length(p.geom)<=262144 THEN p.geom END FROM rtree_lines_geom r CROSS JOIN lines p ON r.id=p.fid WHERE r.maxx>=? AND r.minx<=? AND r.maxy>=? AND r.miny<=? AND p.other_tags LIKE '%\"natural\"=>\"coastline\"%' LIMIT 1000",(w,e,s,n)):
                        try: shape,_=geometry(row[0])
                        except ValueError: continue
                        raw_vertices+=vertices(shape['coordinates'])
                        if raw_vertices>20000: coast=[];break
                        if shape['type']=='LineString':coast.append(simplified(shape,360/(2**z*2048))['coordinates'])
                    land=coastal_land(coast,(w,s,e,n)) if coast else None
                    uniform=None
                    if not coast:
                        # Neighboring all-water/all-land tiles must also replace
                        # the coarse basemap, otherwise rectangular seams remain.
                        nearest=e+(e-w);cx,cy=(w+e)/2,(s+n)/2
                        for row in src.execute("SELECT CASE WHEN length(p.geom)<=262144 THEN p.geom END FROM rtree_lines_geom r CROSS JOIN lines p ON r.id=p.fid WHERE r.maxx>=? AND r.minx<=? AND r.miny<=? AND r.maxy>=? AND p.other_tags LIKE '%\"natural\"=>\"coastline\"%' LIMIT 1000",(cx,nearest,cy,cy)):
                            try: shape,_=geometry(row[0])
                            except ValueError:continue
                            if shape['type']!='LineString':continue
                            for a,b in zip(shape['coordinates'],shape['coordinates'][1:]):
                                if (a[1]>cy)==(b[1]>cy):continue
                                crossing=a[0]+(cy-a[1])*(b[0]-a[0])/(b[1]-a[1])
                                if cx<=crossing<nearest:
                                    nearest=crossing;uniform='land' if b[1]>a[1] else 'water'
                    if uniform:
                        features.append({'type':'Feature','id':f'coast-{z}-{x}-{y}-uniform','geometry':{'type':'Polygon','coordinates':[[[w,s],[e,s],[e,n],[w,n],[w,s]]]},'properties':{'layer':'multipolygons','natural':uniform,'coastal':True,'minzoom':8}})
                        coast_vertices=5;coast_count=1
                    if land and sum(vertices(r) for r in land)+5<=1250 and len(land)+1<=90:
                        shapes=[('water',[[w,s],[e,s],[e,n],[w,n],[w,s]])]+[('land',r) for r in land]
                        for k,(kind,ring) in enumerate(shapes):
                            features.append({'type':'Feature','id':f'coast-{z}-{x}-{y}-{k}','geometry':{'type':'Polygon','coordinates':[ring]},'properties':{'layer':'multipolygons','natural':kind,'coastal':True,'minzoom':8}})
                            coast_vertices+=len(ring);coast_count+=1
                specs=[('lines',['highway','waterway','railway'],"p.highway IN ('motorway','motorway_link','trunk','trunk_link','primary','secondary','tertiary') OR p.waterway IN ('river','canal')",125),
                       ('multipolygons',['natural','landuse','leisure'],"p.natural IN ('water','wood','wetland') OR p.landuse IN ('forest','grass','recreation_ground','meadow') OR p.leisure IN ('park','garden','nature_reserve')",90),
                       ('points',['place','other_tags'],"p.name IS NOT NULL AND (p.place IS NOT NULL OR p.other_tags LIKE '%shop%' OR p.other_tags LIKE '%amenity%')",30)]
                if z >= 14:
                    specs=[('lines',['highway','waterway','railway'],"p.highway IS NOT NULL OR p.waterway IS NOT NULL OR p.railway IS NOT NULL",125),
                           ('multipolygons',['building','natural','landuse','leisure'],"p.building IS NOT NULL OR p.natural IS NOT NULL OR p.landuse IS NOT NULL OR p.leisure IS NOT NULL",90),
                           ('points',['place','other_tags'],"p.name IS NOT NULL",30)]
                for table,fields,predicate,limit in specs:
                    used=coast_vertices if table=='multipolygons' else 0; count=coast_count if table=='multipolygons' else 0
                    groups={}
                    # Geographic labels get first claim on the small point budget.
                    passes=["p.place IN ('city','town')", "p.place IS NOT NULL AND p.place NOT IN ('city','town')", "p.place IS NULL"] if table=='points' else ['1']
                    if table=='multipolygons' and z<14:
                        river="coalesce(p.other_tags,'') LIKE '%\"water\"=>\"river\"%'" if has_area_tags else '0'
                        passes=[f"p.natural = 'water' AND ({river})",f"p.natural = 'water' AND NOT ({river})", "coalesce(p.natural,'') != 'water'"]
                    if table=='lines':
                        passes=["p.highway IN ('motorway','trunk')", "p.highway = 'primary'", "p.highway IN ('motorway_link','trunk_link')", "(p.highway IS NULL OR p.highway NOT IN ('motorway','motorway_link','trunk','trunk_link','primary')) AND p.waterway IN ('river','canal')", "p.highway IN ('secondary','tertiary') AND (p.waterway IS NULL OR p.waterway NOT IN ('river','canal'))"]
                    if z >= 14 and table=='lines':
                        passes=["p.highway IN ('motorway','motorway_link','trunk','trunk_link','primary','secondary','tertiary')",
                                "coalesce(p.highway,'') NOT IN ('motorway','motorway_link','trunk','trunk_link','primary','secondary','tertiary')"]
                    for extra in passes:
                        deadline=time.monotonic()+10
                        src.set_progress_handler(lambda:int(time.monotonic()>deadline),1000)
                        sql=f"SELECT p.fid,CASE WHEN length(p.geom)<=262144 THEN p.geom END,substr(p.name,1,160),{','.join('substr(p.'+v+',1,512)' for v in fields)} FROM rtree_{table}_geom r CROSS JOIN {table} p ON r.id=p.fid WHERE r.maxx>=? AND r.minx<=? AND r.maxy>=? AND r.miny<=? AND ({predicate}) AND ({extra}) LIMIT 10000"
                        for row in src.execute(sql,(w,e,s,n)):
                            if count>=limit and not (table=='lines' and z<14): limited=True; break
                            try: shape,_=geometry(row[1])
                            except ValueError: limited=True; continue
                            shape=simplified(shape,360/(2**z*1024))
                            if table=='lines' and z<14:
                                lines=[shape['coordinates']] if shape['type']=='LineString' else shape['coordinates']
                                pieces=[part for line in lines for part in clip_line(line,(w,s,e,n))]
                                if not pieces:continue
                                shape={'type':'MultiLineString','coordinates':pieces}
                            if table=='multipolygons' and z<14 and shape['type'] in ('Polygon','MultiPolygon'):
                                shape=clip_polygon(shape,(w,s,e,n))
                                if not shape['coordinates']:continue
                            nv=vertices(shape['coordinates'])
                            if used+nv>1250: limited=True; continue
                            props=dict(zip(fields,row[3:])); props.pop('other_tags',None)
                            minimum=8
                            if table=='lines' and props.get('highway') in ('secondary','tertiary'): minimum=10
                            if table=='points': minimum=8 if props.get('place') in ('city','town') else 10 if props.get('place') else 12
                            props.update(name=row[2] or '',layer=table,minzoom=minimum)
                            feature_id=f'{table}-{row[0]}-{z}-{x}-{y}' if table=='multipolygons' and z<14 else f'{table}-{row[0]}'
                            f={'type':'Feature','id':feature_id,'geometry':shape,'properties':props}
                            if table=='lines' and z<14:
                                group=(props.get('highway'),props.get('waterway'),props.get('railway'),props['name'])
                                existing=groups.get(group)
                                if existing is not None:
                                    existing['geometry']['coordinates'].extend(shape['coordinates']);used+=nv;continue
                                if count>=limit:limited=True;continue
                                f['id']=f'roads-{z}-{x}-{y}-{count}'
                                groups[group]=f
                            features.append(f); used+=nv; count+=1
                tile={'type':'FeatureCollection','features':features,'limited':limited}
                data=json.dumps(tile,separators=(',',':'))
                while len(data.encode())>MAX_TILE_BYTES:
                    tile['features'].pop();tile['limited']=True;data=json.dumps(tile,separators=(',',':'))
                dst.execute('INSERT INTO tiles VALUES(?,?,?,?)',(z,x,y,data));dst.commit()
            print(f'Built zoom {z}',flush=True)
        after=source.stat()
        if (after.st_size,after.st_mtime_ns)!=(source_stat.st_size,source_stat.st_mtime_ns): raise ValueError('Source changed during build')
        with source.open('rb') as stream: digest=hashlib.file_digest(stream,'sha256').hexdigest()
        meta={'schema':2,'levels':list(LEVELS),'coverage':coverage,'source':source.name,'sha256':digest,'bytes':source_stat.st_size,'mtime_ns':source_stat.st_mtime_ns,'license':'ODbL','attribution':'OpenStreetMap contributors'}
        dst.execute('INSERT INTO metadata VALUES(?)',(json.dumps(meta),));dst.commit()
    stage.replace(output)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);a=p.parse_args();build(a.source,a.output)
