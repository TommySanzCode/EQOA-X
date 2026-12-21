"""Compare the real controller, walker and view pipeline with frozen Xbox Build 06."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import statistics
import struct
import subprocess
import tempfile
from reviewed import checked_06, HERE, XBOX, sha

TOOLS=Path('C:/msys64/mingw64/bin')
ENV=dict(os.environ,PATH=str(TOOLS)+';'+os.environ['PATH'])

def build(src,out,flag='TEST_REAL_WALK'):
    native=XBOX.parent/'reverse_engineering/native_prototype'
    cmd=[TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off','-DNOMINMAX',
         '-DWIN32_LEAN_AND_MEAN','-D'+flag,'-I',HERE,'-I',src,'-I',XBOX/'input',
         '-I',native/'zone_walk_link','-I',XBOX.parent/'include',HERE/'walk_test.cpp',
         src/'region.cpp',src/'media.cpp',src/'walk_bridge.cpp',src/'sky.cpp','-o',out]
    subprocess.run(cmd,env=ENV,check=True)

def run(binary,points,data,results):
    args=[binary,'--motion',points,results]
    out=subprocess.run(args,env=ENV,cwd=data.parent,check=True,stdout=subprocess.PIPE,timeout=180)
    rows=[s.split() for s in out.stdout.decode().splitlines()]
    if len(rows)!=36 or len(set(r[4] for r in rows))!=1:raise ValueError('Bad route set')
    size=int(rows[0][4])
    raw=results.read_bytes()
    if len(raw)!=(size+16)*240*len(rows):raise ValueError('Missing frames')
    expected=bytearray()
    times=[]
    for base in range(0,len(raw),size+16):
        expected.extend(raw[base:base+size])
        times.append(struct.unpack_from('<4I',raw,base+size))
    active=sum(float(r[5])>.5 and float(r[6])>.15 for r in rows)
    if active<30:raise ValueError('Insufficient movement')
    return bytes(expected),size,times,active

def summary(times):
    wall,select,update,calls=zip(*times)
    def ranks(xs):
        return dict(median=statistics.median(xs),p95=sorted(xs)[(len(xs)*95-1)//100],
                    p99=sorted(xs)[(len(xs)*99-1)//100],mean=round(statistics.mean(xs),2))
    return dict(elapsed_ns=ranks(wall),select_kcycles=ranks(select),update_kcycles=ranks(update),
                select_calls=sum(calls),frames=len(times))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('points',type=Path)
    p.add_argument('data',type=Path)
    p.add_argument('--output',type=Path)
    a=p.parse_args()
    if a.output and a.output.exists():p.error('Use a fresh report name')
    data=a.data.resolve(strict=True)
    views=json.loads(a.points.read_text())
    if data.name!='data' or len(views)!=12 or set(v['world'] for v in views)!=set(range(6)):
        p.error('Provide 12 local stops and the media directory')
    src={'reference':checked_06(),'current':XBOX/'src'}
    with tempfile.TemporaryDirectory(dir=HERE/'runs') as tmp:
        root=Path(tmp)
        points=root/'input.bin'
        points.write_bytes(b''.join(struct.pack('<II3f',v['world'],v['zone'],*v['feet']) for v in views))
        bins={name:root/(name+'.exe') for name in src}
        for name,folder in src.items():build(folder,bins[name])
        logs={name:[] for name in bins}
        states=None
        for name in ['reference','current','current','reference']:
            current,size,times,active=run(bins[name],points,data,root/'states.bin')
            if states is None:
                states=current
            if states!=current:
                offset=next((i for i,(a,b) in enumerate(zip(states,current)) if a!=b),0)
                raise ValueError(f'Changed movement state in {name}, frame {offset//size}, offset {offset%size}')
            logs[name].extend(times)
            print(name,summary(times),flush=True)
        report=dict(frames=8640,trial_frames=240,trials=36,moved=active,order=['reference','current','current','reference'],
                    data_sha256=hashlib.sha256(states).hexdigest(),state_bytes=size,points_sha256=sha(points),
                    region_sha256={name:sha(s/'region.cpp') for name,s in src.items()},
                    desktop={name:summary(v) for name,v in logs.items()})
        print('Identical desktop movement states across four passes,',active,'moving and turning trials of 36')
        if a.output:
            with a.output.open('x') as f:json.dump(report,f,indent=2)

if __name__=='__main__':main()
