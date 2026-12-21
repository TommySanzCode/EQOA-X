"""Connect the EE's projection W column to Q in interpreted VU1 textured strips."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from reverse_engineering.native_prototype.camera_projection import source_oracle as ee
from tools.ee_render import Scene, Pass, globals_qwords, material_qwords, clip_matrix
from tools.vu_draw import DrawVU,real
from tools.gif_path import decode
from verify_release import check

def verify():
    words,proof=ee.source()
    check(len(words)==36 and proof['checked_words']==36,'Frustum routine differs')
    data=DrawVU()
    checks=[]
    total_steps=0
    # Controlled Frustum arguments, including an asymmetric frustum.
    rects=[(-.075,.075,.052,-.052,.1,200),(-.075,.075,.052,-.052,.1,800),
           (-.031,.049,.025,-.035,.05,500),(-.1,.1,.1,-.1,.1,1000)]
    depths=[.5,1,2,4,8,16,20,30,39.5,39.75,40,50,55,64,72,76,78,79,
            79.25,79.40625,79.46875,79.5,79.53125,80,82,96,128]
    for i,args in enumerate(rects):
        mat,n,_=ee.execute([ee.bits(x) for x in args],words)
        total_steps+=n
        check(mat[3::4]==[0,0,ee.bits(1.),0],'Projection W changed')
        p=tuple(tuple(map(ee.flt,mat[j:j+4])) for j in range(0,16,4))
        viewport=clip_matrix(0,0,640,448,640,448,1,65535)
        for offset in (0,16):
            model=((1,0,0,0),(0,1,0,0),(0,0,1,0),(0,0,-offset,1))
            state=globals_qwords(Scene(model=model,viewport=viewport,projection=p))
            state.update(material_qwords([Pass(flags=6)],fog=True))
            for j,d in enumerate(depths):
                bank=21 if (i+j+offset//16)%2==0 else 314
                data.setup(state,bank)
                # Deliberately vary depth within a single triangle.
                zs=[d,d+.125,d+.25]
                pts=[(-.06,-.06,0,0),(.06,-.06,1,0),(0,.06,.5,1)]
                strip=[((x*z,y*z,z+offset),(u,v,1),(0,0,-1),(1,1,1,1))
                       for z,(x,y,u,v) in zip(zs,pts)]
                packet=[decode(raw) for pc,addr,raw in data.draw(strip) if addr==539]
                check(len(packet)==1 and len(packet[0][1])==3,'Missing strip')
                prim,verts=packet[0]
                check(prim&16 and not prim&256,'Expected STQ format')
                for k,((v,_),z) in enumerate(zip(verts,zs)):
                    q=ee.bits(1.0/z)
                    check(ee.bits(v.q)==q==ee.bits(real(data.mem[143+k*3][2])),'Wrong Q')
                checks.append(dict(projection=i,translation=-offset,bank=bank,depths=zs,
                                   q=[v.q for v,_ in verts]))
    return dict(ee_words=len(words),ee_steps=total_steps,vu_steps=data.steps,
                projection_cases=len(rects),triangles=len(checks),vertices=3*len(checks),
                mismatches=0,probes=checks)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out',type=Path)
    arg=cli.parse_args()
    report=verify()
    print({k:v for k,v in report.items() if k!='probes'})
    if arg.out:
        with arg.out.open('x') as f:json.dump(report,f,indent=2)
