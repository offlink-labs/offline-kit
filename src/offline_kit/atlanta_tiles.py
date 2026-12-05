"""Small precomputed GeoJSON tiles; runtime never scans the source GeoPackage."""
import hashlib
import json
import math
import sqlite3

COVERAGE = (-84.65, 33.5, -84.1, 34.05)
CACHE_PATH = 'maps/derived/atlanta-overview.sqlite'
PROFILES = {
    'us-georgia': (CACHE_PATH, COVERAGE),
    'uk-london': ('maps/derived/uk-london-overview.sqlite', (-.45,51.25,.20,51.75)),
    'pt-lisbon': ('maps/derived/pt-lisbon-overview.sqlite', (-9.45,38.5,-8.95,38.95)),
    'us-new-york-city': ('maps/derived/us-new-york-city-overview.sqlite', (-74.3,40.45,-73.65,41.0)),
    'es-valencia': ('maps/derived/es-valencia-overview.sqlite', (-.65,39.2,-.1,39.75)),
}
LEVELS = (8, 10, 11, 12, 13, 14)
MAX_TILES = 16
MAX_TILE_BYTES = 256 * 1024


def tile_xy(lon, lat, z):
    n = 2 ** z
    return (int((lon + 180) / 360 * n),
            int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n))


def tile_bounds(x, y, z):
    n = 2 ** z
    lat = lambda v: math.degrees(math.atan(math.sinh(math.pi * (1 - 2*v/n))))
    return x/n*360-180, lat(y+1), (x+1)/n*360-180, lat(y)


def tiles_for(bounds, z):
    w,s,e,n = bounds
    x0,y0 = tile_xy(w,n,z)
    x1,y1 = tile_xy(e,s,z)
    return [(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)]


def simplified(shape, tolerance):
    """Radial simplification with closed rings retained; bounded input decoder upstream."""
    def line(points, ring=False):
        kept = [points[0]] if points else []
        for p in points[1:-1]:
            if sum((p[i]-kept[-1][i])**2 for i in (0,1)) >= tolerance*tolerance:
                kept.append(p)
        if len(points)>1: kept.append(points[-1])
        if ring and len(kept)<4: return points[:3]+[points[0]] if len(points)>=4 else points
        return kept
    kind, c = shape['type'], shape['coordinates']
    if kind == 'LineString': c = line(c)
    elif kind == 'MultiLineString': c = [line(p) for p in c]
    elif kind == 'Polygon': c = [line(p,True) for p in c]
    elif kind == 'MultiPolygon': c = [[line(p,True) for p in poly] for poly in c]
    return {'type':kind,'coordinates':c}


def vertices(c):
    if c and isinstance(c[0], (float,int)): return 1
    return sum(vertices(x) for x in c)


def read_tiles(connection, bounds, zoom, coverage=COVERAGE, previous=None, version=None, visibility_zoom=None):
    w,s,e,n = bounds
    cw,cs,ce,cn = coverage
    clipped = (max(w,cw), max(s,cs), min(e,ce), min(n,cn))
    if clipped[0]>=clipped[2] or clipped[1]>=clipped[3]:
        return {'type':'FeatureCollection','features':[], 'limited':False,'overview':zoom<14,'prepared':True,'coverage':coverage}
    available = [row[0] for row in connection.execute('SELECT DISTINCT z FROM tiles')] or [8,10,12]
    # Overview views can use one finer prepared level when it fits the same
    # tile budget. Keep detailed (building/street) tiles exclusive to zoom 14+.
    ceiling = min(13, math.ceil(zoom) + 1) if zoom < 14 else zoom
    level = max(z for z in available if z<=ceiling)
    while len(tiles_for(clipped,level))>MAX_TILES and level>8:
        level = max(z for z in available if z < level)
    result, seen, size = [], set(), 0
    counts = {'lines':0,'multipolygons':0,'points':0}
    verts = dict.fromkeys(counts,0)
    limits = {'lines':2000,'multipolygons':1500,'points':500}
    limited = False
    visible = tiles_for(clipped,level)[:MAX_TILES]
    # Spend only unused tile slots on a small pan buffer. Never coarsen the
    # visible map or let neighboring tiles consume its feature budget first.
    dx,dy=(e-w)*.2,(n-s)*.2
    padded=(max(w-dx,cw),max(s-dy,cs),min(e+dx,ce),min(n+dy,cn))
    neighbors=[p for p in tiles_for(padded,level) if p not in visible]
    cx,cy=tile_xy((clipped[0]+clipped[2])/2,(clipped[1]+clipped[3])/2,level)
    neighbors.sort(key=lambda p:(p[0]-cx)**2+(p[1]-cy)**2)
    visible.sort(key=lambda p:(p[0]-cx)**2+(p[1]-cy)**2)
    selected=visible+neighbors[:MAX_TILES-len(visible)]
    # Include order: budget truncation makes ordering part of the result.
    token = hashlib.sha256(json.dumps([version, coverage, level, zoom < 14, zoom if visibility_zoom is None else visibility_zoom, selected]).encode()).hexdigest()
    if version is not None and previous == token:
        return {'unchanged': True, 'tileToken': token}
    for x,y in selected:
        row = connection.execute('SELECT data FROM tiles WHERE z=? AND x=? AND y=?',(level,x,y)).fetchone()
        if not row: continue
        if len(row[0])>MAX_TILE_BYTES: raise ValueError('Oversized overview tile')
        tile = json.loads(row[0]); limited |= tile['limited']
        for f in tile['features']:
            if f['id'] in seen or f['properties']['minzoom']>zoom: continue
            layer=f['properties']['layer']; count=vertices(f['geometry']['coordinates'])
            encoded=len(json.dumps(f,separators=(',',':')))
            if counts[layer]>=limits[layer] or verts[layer]+count>20000 or size+encoded>MAX_TILES*MAX_TILE_BYTES:
                limited=True; continue
            seen.add(f['id']); counts[layer]+=1; verts[layer]+=count; size+=encoded; result.append(f)
    return {'type':'FeatureCollection','features':result,'limited':limited,'overview':zoom<14,'prepared':True,'coverage':coverage,'tileToken':token}
