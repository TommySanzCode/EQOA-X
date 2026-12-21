"""Validate the Xbox profile lookup and camera distance against SUPPORT.

Profile and time tables are executed using linked instructions. Double
conversions and trigonometry use Python. This does not execute the GS.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import math,struct
from tools.pose_oracle import PoseEE,bits,real,Word,BASE
SCENE=0x28000
class SkyEE(PoseEE):
    def __init__(self):
        super().__init__()
        for pc,size in [(0x882c60,5064),(0x8aaa98,2396),(0x885418,268),(0x821fc8,8),(0x8ab690,664),(0x87e198,68)]:
            self.words.update({a:Word.unpack_from(self.image,a-BASE)[0] for a in range(pc,pc+size,4)})
    def service(self,pc,r,f):
        def db(a):return struct.unpack('<Q',struct.pack('<d',a))[0]
        def num(a):return struct.unpack('<d',struct.pack('<Q',a&0xffffffffffffffff))[0]
        if pc==0x8e0880:r[2]=db(real(f[12]))
        elif pc==0x8dfc88:f[0]=bits(num(r[4]))
        elif pc==0x8df450:r[2]=db(num(r[4])-num(r[5]))
        elif pc==0x8df9e0:r[2]=int(num(r[4])>num(r[5]))-int(num(r[4])<num(r[5]))
        elif pc==0x126368:f[0]=bits(math.cos(real(f[12])))
        else:super().service(pc,r,f)

GRID=0x30000
EYE=0x3a000
BLEND=0x3a200
PLANES=0x3a300
def grid(m,d):
    rowsz,nrows,sub,cell,x,z=struct.unpack_from('<3I3f',d)
    assert rowsz*nrows==len(d)-24 and rowsz%sub==nrows%sub==0
    world=SCENE+4
    struct.pack_into('<II4fI',m.mem,world+0x18,nrows//sub,rowsz//sub,cell,x,0.,z,sub)
    m.store(world+0x50,len(d)-24)
    m.store(world+0x54,GRID)
    m.mem[GRID:GRID+len(d)-24]=d[24:]
    return rowsz,nrows,sub,cell,x,z
def steps(m,pos):
    struct.pack_into('<3f',m.mem,EYE,*pos)
    m.run(0x8ab690,SCENE+4,EYE,BLEND)
    m.run(0x885418,SCENE,BLEND,PLANES,PLANES+4)
    return struct.unpack_from('<4I4f',m.mem,BLEND),struct.unpack_from('<ff',m.mem,PLANES)

import argparse,json,subprocess,tempfile
HERE=Path(__file__).resolve().parent
def compare(data):
    m=SkyEE()
    if m.run(0x821fc8,0)!=1:raise AssertionError("point-light count")
    m.run(0x882c60,SCENE)
    m.run(0x8aaa98,SCENE+4)
    sky=(data/'sky.idx').read_bytes()
    if sky[:4]!=b'XS01':raise ValueError('sky header')
    def error(a,b):
        if not all(math.isfinite(x) for x in (*a,*b)):raise ValueError("invalid float")
        return max(abs(x-y) for x,y in zip(a,b,strict=True))
    hour_delta=0.
    profile_delta=0.
    for i in range(24):
        h=struct.unpack_from('<27f',m.mem,SCENE+0x1ff4+i*108)
        ref=(*h[:3],*h[4:7],*h[11:14],*h[15:18],*h[19:22],*h[23:26],*h[8:11])
        hour_delta=max(hour_delta,error(ref,struct.unpack_from('<21f',sky,1500+i*84)))
    for i in range(22):
        p=struct.unpack_from('<6fIfIf',m.mem,SCENE+0x5c+i*40)
        profile_delta=max(profile_delta,error((*p[:2],p[7],p[9],*p[2:6],p[6],p[8]),
                                              struct.unpack_from('<8fII',sky,620+i*40)))
    samples,controls=[],[]
    for w in range(7):
        cols,rows,sub,cell,x,z=grid(m,(data/f'w{w}.grid').read_bytes())
        step=cell/sub
        cases=[(col+.5,row+.5) for row in range(rows) for col in range(cols)]
        cases+= [(col+.853,row+.677) for row in range(0,rows,3) for col in range(0,cols,3)]
        cases+=[(-1,-1),(0,0),(cols,rows),(cols+1,rows+1),(.25,rows+.9)]
        for i,(u,v) in enumerate(cases):
            pos=struct.unpack('<3f',struct.pack('<3f',x-cell*.5+step*u,10,z-cell*.5+step*v))
            blend,planes=steps(m,pos)
            winner=max(range(4),key=lambda k:blend[k+4])
            samples.append(struct.pack('<I4f',w,*pos,float(i%24)))
            controls.append((blend[winner],*planes,planes[1]))
    with tempfile.TemporaryDirectory(dir=HERE,prefix='sky-') as tmp:
        src,res=Path(tmp)/'in.bin',Path(tmp)/'out.bin'
        src.write_bytes(b''.join(samples))
        subprocess.run([sys.executable,'-B',HERE/'walk_test.py','--skies',src,res],check=True,timeout=100)
        values=list(struct.iter_unpack('<I15f',res.read_bytes()))
    worst=0.
    for i,(a,b) in enumerate(zip(controls,values,strict=True)):
        if a[0]!=b[0]:raise ValueError(f"profile choice {i}: {a} vs {b[:4]}")
        worst=max(worst,error(a,b[:4]))
    result=dict(ee_steps=m.steps,point_lights=1,hours=24,profiles=22,worlds=7,
                positions=len(samples),hour_max_error=hour_delta,profile_max_error=profile_delta,
                distance_max_error=worst)
    print(result)
    if hour_delta>1e-6 or profile_delta>1e-6 or worst!=0:raise ValueError('terrain profiles diverged')
    return result

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--report',type=Path)
    args=cli.parse_args()
    result=compare(HERE.parent/'dist/EQOA/data')
    if args.report:args.report.write_text(json.dumps(result,indent=2)+'\n')
