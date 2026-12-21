"""Find deterministic views in all gameplay zones, including empty ocean edges.
Run the real Xbox room, portal and sky selection on the desktop before making the fixture.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import numpy as np
from scipy.spatial import cKDTree
from route_points import DATA,HERE,zones

LAB=HERE/'runs/boot-focus'
PLACE=struct.Struct('<3Ii5f4B6f2I')

def eyes(d,idx,geo):
    n=d['terrain']+d['props']
    idx.seek(d['offset']+d['size']-n*72)
    places=list(PLACE.iter_unpack(idx.read(n*72)))
    b=d['bounds']
    mid=np.array([(b[i]+b[i+3])*.5 for i in (0,2)])
    def centre(p):return ((p[13]+p[16])/2,(p[15]+p[18])/2)
    terrain=places[:d['terrain']]
    centres=np.array([centre(p) for p in terrain])
    props=np.array([(p[4],p[6]) for p in places[d['terrain']:] if p[1]])
    pop=np.zeros(len(terrain))
    if len(props):
        pop=cKDTree(props).query_ball_point(centres,r=180,return_length=True)
    # Prefer real geometry near lots of objects. Spread the other choices out
    # to include the edges, rather than always testing a zone's central tile.
    score=np.log1p(pop)+.25*np.log1p([p[1] for p in terrain])-.0007*np.linalg.norm(centres-mid,axis=1)
    picked=[]
    for i in np.argsort(-score,kind='stable'):
        if any(np.linalg.norm(centres[i]-q)<240 for q in picked):continue
        place=terrain[i]
        if place[1]<16:continue
        geo.seek(place[0])
        v,nj,ns,skin=struct.unpack('<4I',geo.read(16))
        if not v or not nj or skin or 16+28*v+ns*72+2*nj>place[1]:continue
        pts=np.frombuffer(geo.read(28*v),dtype='<f4').reshape(-1,7)[:,:3]
        geo.seek(ns*72,1)
        tri=pts[np.frombuffer(geo.read(2*nj),dtype='<u2').reshape(-1,3)]
        a=tri[:,1]-tri[:,0]
        c=tri[:,2]-tri[:,0]
        area=np.abs(a[:,0]*c[:,2]-a[:,2]*c[:,0])
        if max(area)<.01:continue
        pos=tri[int(np.argmax(area))].mean(axis=0)
        pos[1]+=5.0
        if not np.all(np.isfinite(pos)):raise ValueError('non-finite surface')
        yield [float(x) for x in pos]
        picked.append(centres[i])
        if len(picked)>=4:return
    if not picked:
        yield [float(mid[0]),float(b[4]+4),float(mid[1])]

def generate(outfile,cached=False):
    candidates=[]
    hashes={}
    for w in range(6):
        with (DATA/f'data/w{w}.idx').open('rb') as idx,(DATA/f'data/w{w}.geo').open('rb') as geo:
            hashes[str(w)]=hashlib.file_digest(idx,'sha256').hexdigest()
            for d in zones(w):
                if d['used']>655360:raise ValueError(d)
                for eye in eyes(d,idx,geo):candidates.append((d,eye))
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        src=Path(tmp)/'points.bin'
        out=Path(tmp)/'counts.bin'
        with src.open('wb') as f:
            for d,p in candidates:f.write(struct.pack('<I3f',d['world'],*p))
        subprocess.run([sys.executable,'-B',HERE/'walk_test.py',*(['--cached'] if cached else []),
                        '--survey',src,out],check=True)
        rows=list(struct.iter_unpack('<10i',out.read_bytes()))
    selected={}
    for (d,eye),(zone,room,*counts) in zip(candidates,rows,strict=True):
        if d['zone']!=zone:continue
        draws=counts[::2]
        indices=counts[1::2]
        key=d['world'],zone
        item=dict(world=d['world'],zone=zone,room=room,eye=eye,draws=draws,indices=indices,
                  used=d['used'],terrain=d['terrain'],props=d['props'])
        def score(r):return min(r['draws'])>0,r['room']>=0,sum(r['indices']),min(r['draws'])
        if key not in selected or score(item)>score(selected[key]):selected[key]=item
    missing=[(w,d['zone']) for w in range(6) for d in zones(w) if (w,d['zone']) not in selected]
    print('Candidates',len(rows),'selected',len(selected),'missing',missing)
    print('Empty headings',[(k,v['draws']) for k,v in selected.items() if min(v['draws'])==0][:20])
    print('No room',[(k,v['room']) for k,v in selected.items() if v['room']<0][:20])
    if missing:raise ValueError('Unlocated zones')
    with outfile.open('x') as f:json.dump(dict(index_hash=hashes,views=list(selected.values())),f,indent=2)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('outfile',type=Path)
    p.add_argument('--cached',action='store_true')
    a=p.parse_args()
    generate(a.outfile.resolve(),a.cached)
