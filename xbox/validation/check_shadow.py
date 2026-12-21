"""Compare the production C++ projection with the linked Frontiers instructions."""
from pathlib import Path
import argparse, json, math, os, random, struct, subprocess, tempfile
from shadow_ee import HERE, ShadowEE

SLOTS=[5,6,4,7,0,1]
def vector(*xs):
    fmt=f'<{len(xs)}f'
    return struct.unpack(fmt,struct.pack(fmt,*xs))

def case(eye=(0.,0.,0.),yaw=0.,pitch=0.,scale=1.,nodes=None,tris=None):
    x,y,z=eye
    c,s=math.cos(yaw)*scale,math.sin(yaw)*scale
    a,b=math.sin(pitch),math.cos(pitch)
    mat=vector(c,0,-s,0,a*s,b*scale,a*c,0,b*s,-a*scale,b*c,0,x,y,z,1)
    def world(q):
        return vector(*(sum(q[j]*mat[4*j+i] for j in range(3))+eye[i] for i in range(3)))
    if nodes is None:
        nodes=[(.25,.15,.16),(-.27,.15,.16),(.16,.9,-.16),(-.19,.95,-.16),(.68,.7,.04),(-.5,.7,-.61)]
    bone={k:world(v) for k,v in zip(SLOTS,nodes)}
    if tris is None:tris=[[-4,0,-4,4,0,-4,0,0,4]]
    return mat,bone,[vector(*(v+eye[i%3] for i,v in enumerate(t))) for t in tris]

def tests():
    yield 'level',case()
    yield 'no nodes',case(nodes=[])
    yield 'one missing',case(yaw=.53,nodes=[(-.15,.6,.3)])
    yield 'zero contact',case(tris=[[-1,.51,-2,1,.51,-2,0,.51,2],[-1,-1.1,-2,1,-1.1,-2,0,-1.1,2]])
    yield 'ceiling',case(tris=[[-4,0,-4,0,0,4,4,0,-4]])
    yield 'on edges',case(nodes=[],tris=[[-.2,0,-.2,.2,0,-.2,0,0,.2]])
    yield 'stair',case(tris=[[-1,-.66,-2,0,-.66,-2,0,-.66,2],
                             [0,-.66,-2,0,.25,-2,0,.25,2],[0,.25,-2,1,.25,-2,0,.25,2]])
    for a in [15,70,79.99,79.99999,80.,80.00001,80.01,88]:
        t=math.tan(math.radians(a))
        yield f'slope {a}',case(tris=[[-2,-2*t,-2,2,-2*t,-2,0,2*t,2]])
    yield 'cap',case(tris=[[-4,0,-4,4,0,-4,0,0,4]]*105)
    yield 'halas',case((13032.3671875,54.12599945,4308.07421875),-.78,.12,.92)
    rng=random.Random(340004)
    for i in range(48):
        coord=15000 if i%2 else 10
        pos=(rng.uniform(-coord,coord),rng.uniform(-55,650),rng.uniform(-coord,coord))
        tris=[[rng.uniform(-2,2) for _ in range(9)] for _ in range(7)]
        yield f'pose {i}',case(pos,rng.uniform(-3.14,3.14),rng.uniform(-.65,.65),
                                rng.uniform(.4,2.4),tris=tris)

def run():
    cases=list(tests())
    gpp=Path('C:/msys64/mingw64/bin/g++.exe')
    env=dict(os.environ,PATH=str(gpp.parent)+';'+os.environ['PATH'])
    with tempfile.TemporaryDirectory(dir=HERE,prefix='shadow-') as d:
        exe,src,res=[Path(d)/p for p in ('test.exe','cases.bin','out.bin')]
        subprocess.run([gpp,'-std=c++17','-O2','-fno-fast-math','-ffp-contract=off',
                        '-I',HERE.parent/'src',HERE/'check_shadow.cpp','-o',exe],
                       env=env,check=True,timeout=60)
        with src.open('wb') as f:
            for _,(m,nodes,tris) in cases:
                f.write(struct.pack('<I16f',len(tris),*m))
                for k in SLOTS:f.write(struct.pack('<3f',*nodes.get(k,m[12:15])))
                for tri in tris:f.write(struct.pack('<9f',*tri))
        subprocess.run([exe,src,res],check=True,env=env,timeout=20)
        data=res.read_bytes()
    ref=ShadowEE()
    off=0
    errors=[0.]*4
    rows=[]
    for name,(m,slots,tris) in cases:
        box,vertices=ref.project(m,slots,tris)
        *got,n=struct.unpack_from('<6fI',data,off)
        off+=28
        values=list(struct.iter_unpack('<6f',data[off:off+n*72]))
        off+=n*72
        if len(vertices)!=len(values):raise ValueError(f'{name} count {len(vertices)} / {len(values)}')
        if name in ('ceiling','zero contact','slope 80.01','slope 88'):assert not n
        if name=='cap':assert n==200
        delta=[abs(x-y) for a,b in zip(vertices,values) for x,y in zip(a,b)]
        if not all(math.isfinite(v) for v in [*got,*delta]):raise ValueError(name)
        e=[max(abs(x-y) for x,y in zip(box,got))]
        for k in [(0,1,2),(3,4),(5,)]:
            e.append(max((v for i,v in enumerate(delta) if i%6 in k),default=0.))
        errors=[max(a,b) for a,b in zip(e,errors)]
        rows.append(dict(case=name,triangles=n,max_error=e))
    assert off==len(data)
    return dict(cases=len(rows),triangles=sum(x['triangles'] for x in rows),max_error=errors,
                fields=['query_bounds','position','uv','alpha'],ee_steps=ref.steps+ref.subquery.steps,details=rows)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--report',type=Path)
    args=cli.parse_args()
    result=run()
    print({k:v for k,v in result.items() if k!='details'})
    if args.report:args.report.write_text(json.dumps(result,indent=2)+'\n')
    if any(result['max_error']):raise SystemExit("Projection differs from the linked instructions")
