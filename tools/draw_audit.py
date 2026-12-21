"""Differential checks on controlled triangles, including the six clip planes."""
from collections import Counter
import json
import math
import random
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.ee_render import Scene,Pass,material_qwords,globals_qwords
from tools.vu_draw import DrawVU, require, real
from tools.gif_path import build, globals_from, project, polygon, decode

VIEW=((64,0,0,0),(0,64,0,0),(0,0,512,0),(128,128,1024,1))
CLIP=((1,0,0,0),(0,1,0,0),(0,0,1,.125),(0,0,0,1))


def audit(lib,count=384):
    rng=random.Random(0x13d)
    machine=DrawVU()
    counts=Counter()
    errors=Counter()
    def compare(name,error,limit):
        errors[name]=max(errors[name],error)
        require(error<=limit,f'trial {i} {name} delta {error}')
    for i in range(count):
        # Seeded floating inputs keep the tested w strictly positive. The
        # screen transform and clip transform share that w.
        scene=Scene(viewport=VIEW,projection=CLIP,fog=(-27,278,35,250),
                    point=(.5,.25,1.,3.25),point_color=(.3,.2,.1),enabled=(True,True,True))
        state=globals_qwords(scene)
        state.update(material_qwords([Pass(flags=6)],fog=True))
        g=globals_from(state)
        rows=[]
        for j in range(3):
            p=[rng.uniform(-1.9,1.9) for _ in range(3)]
            if i%4==0: p=[x/3 for x in p]
            if i<12:
                p=[list(pt) for pt in ((-.5,-.5,.1),(.5,-.5,.1),(0,.5,.1))][j]
                if j==i%3 or i>=6: p[(i%6)//2]=1.5 if i%2==0 else -1.5
            normal=[rng.uniform(-.5,.5) for _ in range(3)]
            rows.append((p,(rng.uniform(-2,2),rng.uniform(-2,2),1),normal,
                         (rng.random()*.15,rng.random()*.15,rng.random()*.15,1)))
        machine.setup(state,21 if i%2 else 314)
        packets=machine.draw(rows)
        counts['draw_packets']+=sum(1 for p in packets if p[1]==539)
        projected=[project(lib,g,row) for row in rows]
        masks=[code for code,v in projected]
        for j,(code,v) in enumerate(projected):
            for bit in range(6):
                if code&(1<<bit): counts[f'plane_{bit}']+=1
            screen,uv,color=machine.mem[142+j*3:145+j*3]
            for k in range(4):
                mask=0x7fff if k==3 else 0xffffffff
                compare('screen_fixed_units',abs((screen[k]&mask)-(int(v[3][k]*16)&mask)),1)
                compare('lighting',abs(real(color[k])-v[2][k]),2e-6)
                compare('uvq_fog',abs(real(uv[k])-v[1][k]),2e-5)
        union=masks[0]|masks[1]|masks[2]
        rejected=masks[0]&masks[1]&masks[2]
        fans=[vs for _,addr,payload in packets if addr==539
              for prim,vs in [decode(payload)] if prim&7==5]
        vertices=[v for _,v in projected]
        clipped=polygon(lib,g,vertices)
        if not union:
            counts['inside']+=1
            require(not fans and len(clipped)==3,'unexpected fan')
            # Third vertex carries the first observable orientation decision.
            a,b,c=[v[3] for v in vertices]
            cross=(b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])
            require(bool(machine.mem[148][3]&0x8000)==(cross<0),'winding decision')
            continue
        if not clipped:
            counts['shared_plane_rejections' if rejected else 'empty_after_clipping']+=1
            require(not fans,'spurious fan')
            continue
        require(len(fans)==1 and len(fans[0])==len(clipped),f'fan size at {i}')
        counts['clipped']+=1
        counts[f'fan_size_{len(clipped)}']+=1
        for (v,adc),expected in zip(fans[0],clipped):
            _,uv,color,screen=expected
            compare('fan_xy16',max(abs(v.x-int(screen[0]*16)),abs(v.y-int(screen[1]*16))),1)
            compare('fan_z',abs(v.z-int(screen[2])),1)
            compare('fan_fog',abs(v.fog-int(screen[3])),1)
            compare('fan_stq',max(abs(v.s-uv[0]*uv[2]),abs(v.t-uv[1]*uv[2]),abs(v.q-uv[2])),3e-6)
            compare('fan_rgba',max(abs(x-int(y*128)) for x,y in zip(v.color,color)),1)
            counts['clipped_vertices']+=1
    return dict(trials=count,seed=0x13d,counts=dict(sorted(counts.items())),
                max_delta=dict(sorted(errors.items())),distinct_pairs=len(machine.trace),
                steps=machine.steps,indirect={f'{a:03x}->{b:03x}':v for (a,b),v in sorted(machine.calls.items())})


if __name__=='__main__':
    result=audit(build(ROOT/'analysis/bin'))
    (ROOT/'analysis/draw_audit.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(result)
