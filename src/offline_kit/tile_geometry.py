"""Bounded preparation helpers for local overview tiles (no runtime dependency)."""

def clip_line(points, bounds):
    """Liang–Barsky clipping, retaining disjoint pieces and exact tile edges."""
    w,s,e,n=bounds
    pieces=[]
    for a,b in zip(points,points[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1]; lo,hi=0.,1.
        for p,q in ((-dx,a[0]-w),(dx,e-a[0]),(-dy,a[1]-s),(dy,n-a[1])):
            if p==0:
                if q<0: break
            elif p<0: lo=max(lo,q/p)
            else: hi=min(hi,q/p)
            if lo>hi: break
        else:
            if lo<hi:
                start=list(a) if lo==0 else [max(w,min(e,a[0]+lo*dx)),max(s,min(n,a[1]+lo*dy))]
                end=list(b) if hi==1 else [max(w,min(e,a[0]+hi*dx)),max(s,min(n,a[1]+hi*dy))]
                if pieces and pieces[-1][-1]==start: pieces[-1].append(end)
                else: pieces.append([start,end])
    return pieces


def coastal_land(lines, bounds):
    """Close directed OSM coastline fragments on a CCW tile boundary.

    Land is left of OSM coastline. Reject incomplete interior chains instead
    of inventing a shoreline. Closed islands are supported; enclosed water
    rings are left to the ordinary water layer.
    """
    w,s,e,n=bounds; width=e-w; height=n-s; perimeter=2*(width+height)
    key=lambda p:(round(p[0],9),round(p[1],9))
    chains=[list(p) for line in lines for p in clip_line(line,bounds)]
    by_start={key(p[0]):i for i,p in enumerate(chains)}
    consumed=set(); joined=[]
    for i,line in enumerate(chains):
        if i in consumed: continue
        consumed.add(i); line=list(line)
        while key(line[-1])!=key(line[0]):
            j=by_start.get(key(line[-1]))
            if j is None or j in consumed: break
            consumed.add(j); line.extend(chains[j][1:])
        joined.append(line)
    # A chain may have been visited before its predecessor; merge once more.
    changed=True
    while changed:
        changed=False
        for i,a in enumerate(joined):
            for j,b in enumerate(joined):
                if i!=j and key(a[-1])==key(b[0]):
                    joined[i]=a+b[1:]; joined.pop(j);changed=True;break
            if changed:break
    def position(p):
        x,y=p; eps=1e-8
        if abs(y-s)<eps:return x-w
        if abs(x-e)<eps:return width+y-s
        if abs(y-n)<eps:return width+height+e-x
        if abs(x-w)<eps:return 2*width+height+n-y
        return None
    rings=[]; open_lines=[]
    for line in joined:
        if key(line[0])==key(line[-1]):
            area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(line,line[1:]))
            if area<=0:return None # water holes need full polygon topology
            line[-1]=line[0]
            rings.append(line)
        elif position(line[0]) is None or position(line[-1]) is None:return None
        else:open_lines.append(line)
    unused=set(range(len(open_lines)))
    corners=[(0,[w,s]),(width,[e,s]),(width+height,[e,n]),(2*width+height,[w,n])]
    while unused:
        first=min(unused);idx=first;ring=[]
        while True:
            unused.remove(idx);line=open_lines[idx];ring.extend(line if not ring else line[1:])
            end=position(line[-1]); candidates=unused|{first}
            nxt=min(candidates,key=lambda j:(position(open_lines[j][0])-end)%perimeter)
            distance=(position(open_lines[nxt][0])-end)%perimeter
            for t,p in sorted(corners,key=lambda v:(v[0]-end)%perimeter):
                if 1e-10<(t-end)%perimeter<distance-1e-10:ring.append(p)
            ring.append(open_lines[nxt][0])
            if nxt==first:break
            idx=nxt
        rings.append(ring)
    return rings or None


def clip_polygon(shape, bounds):
    """Clip polygon rings to a rectangle without loading neighboring features.

    Boundary bridges for disconnected concave intersections have zero area;
    retained interior rings remain holes. Empty/degenerate rings are omitted.
    """
    w,s,e,n=bounds
    def ring(points):
        out=points[:-1] if points and points[0]==points[-1] else points[:]
        for axis,edge,sign in ((0,w,1),(0,e,-1),(1,s,1),(1,n,-1)):
            before=out;out=[]
            if not before:break
            a=before[-1];ain=sign*(a[axis]-edge)>=0
            for b in before:
                bin=sign*(b[axis]-edge)>=0
                if ain!=bin:
                    t=(edge-a[axis])/(b[axis]-a[axis])
                    p=[a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])];p[axis]=edge
                    out.append(p)
                if bin:out.append(list(b))
                a,ain=b,bin
        clean=[]
        for p in out:
            if not clean or p!=clean[-1]:clean.append(p)
        if clean and clean[0]!=clean[-1]:clean.append(clean[0])
        if len(clean)<4:return []
        area=sum((a[0]-w)*(b[1]-s)-(b[0]-w)*(a[1]-s) for a,b in zip(clean,clean[1:]))
        return clean if abs(area)>1e-16 else []
    polygons=[shape['coordinates']] if shape['type']=='Polygon' else shape['coordinates']
    result=[]
    for polygon in polygons:
        outer=ring(polygon[0]) if polygon else []
        if outer:result.append([outer]+[r for p in polygon[1:] if (r:=ring(p))])
    return {'type':'MultiPolygon','coordinates':result}
