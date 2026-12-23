"""Read converted placements and doorway records for deterministic PC camera probes."""
import struct, math
from pathlib import Path
from probe import B
WORLDS=(*range(7),*range(10,22))
def zones(world):
    data=(B/f'data/w{world}.idx').read_bytes()
    h=struct.unpack_from('<4s7I',data)
    for j in range(h[2]):
        *bounds,at,size,tree,n,terr,cnt=struct.unpack_from('<6f6I',data,32+h[3]+j*48)
        pos=at+tree
        rooms=[]
        for i in range(n):
            ver,length=struct.unpack_from('<II',data,pos)
            pos+=8
            if ver!=2 or length<44:
                rooms.append((1,bounds,[]))
            else:
                flags,*box,links=struct.unpack_from('<I6fI',data,pos+8)
                q=pos+44
                doors=[]
                for _ in range(links):
                    v,to=struct.unpack_from('<II',data,q)
                    q+=8
                    assert q+12*v<=pos+length
                    doors.append((to,list(struct.iter_unpack('<3f',data[q:q+12*v]))))
                    q+=12*v
                rooms.append((flags,box,doors))
            pos+=length
        yield j,bounds,rooms,list(struct.iter_unpack('<IIIi5fI6fII',data[pos:pos+72*cnt]))

def surface(geo,terrain,x,z):
    # Use a triangle centroid instead of height zero. Dense areas may
    # include caves. These are geometry stress views, not spawn points.
    def distance(p):
        dx=max(p[10]-x,x-p[13],0)
        dz=max(p[12]-z,z-p[15],0)
        return dx*dx+dz*dz
    choice=None
    for p in sorted(terrain,key=distance)[:8]:
        if choice and distance(p)>choice[0]:break
        geo.seek(p[0])
        d=geo.read(p[1])
        nv,ni,ns,sk=struct.unpack_from('<4I',d)
        assert not sk and nv and ni
        vs=[struct.unpack_from('<3f',d,16+i*28) for i in range(nv)]
        ix=struct.unpack_from(f'<{ni}H',d,16+nv*28+ns*72)
        for t in range(0,ni-2,3):
            a,b,c=[vs[k] for k in ix[t:t+3]]
            area=(b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2])
            if abs(area)<.01:continue
            q=tuple((u+v+w)/3 for u,v,w in zip(a,b,c))
            v=((q[0]-x)**2+(q[2]-z)**2,-q[1],q)
            if not choice or v<choice:choice=v
    if choice:
        a,b,c=choice[2]
        return a,b+4,c
    p=min(terrain,key=distance)
    return (p[10]+p[13])/2,p[14]+4,(p[12]+p[15])/2

def survey(world):
    import collections
    with (B/f'data/w{world}.geo').open('rb') as geo:
        for j,b,rs,ps in zones(world):
            terrain=[p for p in ps if not p[-1] and p[1]]
            x,z=(b[0]+b[3])/2,(b[2]+b[5])/2
            weights=collections.Counter()
            for p in ps:
                if p[-1]!=1 or not p[1]:continue
                cell=math.floor(p[4]/125),math.floor(p[6]/125)
                weights[cell]+=min(p[1],32768)
            points=[(x,z)]
            if weights:
                (u,v),_=weights.most_common(1)[0]
                points.append(((u+.5)*125,(v+.5)*125))
            for h,(a,c) in enumerate(points):
                px,py,pz=surface(geo,terrain,a,c)
                for k in range(4):
                    yaw=k*math.pi/2+h*.71
                    yield [f'w{world}z{j}s{h}d{k}',world,px,py,pz,yaw,-.10,0,2]
if __name__=='__main__':
    for w in WORLDS:print(w,len(list(survey(w))))
