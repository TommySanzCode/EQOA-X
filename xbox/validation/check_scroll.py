"""Replay SetLayerUVRate, Process and ConstructTextPass against Xbox scroll clocks."""
import argparse
from collections import Counter
import math
import mmap
import os
from pathlib import Path
import struct
import subprocess
import tempfile
from check_wrap import BUILD05, PoseEE, Word, BASE, MATERIAL, RASTER, PACKET, PASS, require

HERE=Path(__file__).resolve().parent
PROCESS=0x818f70
RATE=0x818d60
PAIR=struct.Struct('<ff')
def inventory(folder):
    rates=Counter()
    for stem in ['actors','sky',*(f'w{k}' for k in range(7))]:
        with (folder/(stem+'.geo')).open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as d:
            start=0
            while start<len(d):
                nv,ni,count,skin=struct.unpack_from('<4I',d,start)
                pos=start+16+nv*(36 if skin else 28)
                end=pos+count*72
                start=end+((ni*2+3)&~3)
                require(start<=len(d),'Truncated geometry')
                for p in range(pos,end,72):
                    vec=PAIR.unpack_from(d,p+64)
                    if any(vec):
                        require(all(map(math.isfinite,vec)) and d[p+25]==0,'Unexpected animated surface')
                        rates[vec]+=1
    return rates

def generate(speeds,path):
    m=PoseEE()
    m.words={i:Word.unpack_from(m.image,i-BASE)[0] for a,b in [
        (RATE,0x818dc8),(PROCESS,0x8190b8),(PASS,0x819680),(0x8252f0,0x8252fc)] for i in range(a,b,4)}
    m.store(RASTER+0x448c,1)
    # Include repeated times, opposite endpoints, long gaps and a tick rollover.
    times=[0,33,66,66,1000,2000,2231,10073,20000,99999,3274001,86400020,
           0x70000000,0xe0000000,0xfffffff0,0xffffffff,0x100000012,0x100000072]
    cases=0
    with path.open('xb') as f:
        for vec in sorted(set(speeds)|{(1.,-1.),(0.,0.),(-.75,.625)}):
            m.mem[MATERIAL:MATERIAL+0x180]=bytes(0x180)
            m.store(MATERIAL+8,2)
            m.store(MATERIAL+12,3)
            m.store(MATERIAL+0x30,5)
            m.store(MATERIAL+0xc0,-1)
            PAIR.pack_into(m.mem,MATERIAL+0x58,.125,-.25)
            # The inactive second layer must not move.
            PAIR.pack_into(m.mem,MATERIAL+0xf8,-.35,1.5)
            PAIR.pack_into(m.mem,0x2000,*vec)
            require(m.run(RATE,MATERIAL,0,0x2000)==0,'Rate setter')
            require(m.read(MATERIAL+12)==(7 if any(vec) else 3),'Time update flag')
            for tick in times:
                require(m.run(PROCESS,MATERIAL,tick)==0,'Material process')
                require(m.read(MATERIAL+0x18,8)==tick,'Incorrect time')
                require(PAIR.unpack_from(m.mem,MATERIAL+0x100)==(0.,0.),'Inactive layer moved')
                uv=PAIR.unpack_from(m.mem,MATERIAL+0x70)
                require(m.run(PASS,MATERIAL,0,RASTER,PACKET)==0,'Textured pass')
                require(PAIR.pack(.125+uv[0],-.25+uv[1])==m.mem[PACKET+256:PACKET+264],'UV packet mismatch')
                f.write(struct.pack('<I4f',tick&0xffffffff,*vec,*uv))
                cases+=1
    require(path.stat().st_size==20*cases,'Incomplete tests')
    print(cases,'EE transitions and UV packet translations validated',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path,nargs='?',default=BUILD05)
    a=p.parse_args()
    rates=inventory(a.data)
    print('Scrolling mesh layers',sum(rates.values()),'unique rates',len(rates),'max',max(abs(x) for v in rates for x in v))
    if a.data.resolve()==BUILD05.resolve():
        require(len(rates)==120 and sum(rates.values())==18841,'Unexpected Build 05 scroll inputs')
    tools=Path('C:/msys64/mingw64/bin')
    env=dict(os.environ,PATH=str(tools)+';'+os.environ['PATH'])
    with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
        path=Path(tmp)/'cases.bin'
        generate(rates,path)
        binary=Path(tmp)/'check_scroll.exe'
        subprocess.run([tools/'gcc.exe','-std=gnu11','-O2','-ffp-contract=off','-fno-fast-math',
                        '-I',HERE.parent/'src',HERE/'check_scroll.c','-o',binary],env=env,check=True)
        subprocess.run([binary,path],env=env,check=True)
