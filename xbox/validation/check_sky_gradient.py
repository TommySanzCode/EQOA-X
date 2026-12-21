"""Compare Xbox sky draw inputs in 06c and the candidate against the original EE."""
import argparse
from pathlib import Path
import struct
import tempfile
import json
import subprocess

from check_sky_tint import SkyTint,grid
from check_walking import HERE,XBOX,TOOLS,ENV
from report_graphics import LAB,BUILDS,RUNS
from reviewed import checked_06c,sha
from verify_release import check

MEDIA=BUILDS/'Build-05/EQOA/data'
CAP=RUNS/'local-kkpz_dwr/pad04/boot-trey2wpe'

def run(current):
    m=SkyTint()
    world=-1
    records=[]
    for f in sorted(CAP.glob('field-*.bin')):
        b=f.read_bytes()
        w=struct.unpack_from('<I',b,16)[0]
        if w!=world:
            grid(m,(MEDIA/f'w{w}.grid').read_bytes())
            world=w
        eye=struct.unpack_from('<3f',b,216)
        hour=struct.unpack_from('<f',b,504)[0]
        rgb,_,_=m.tint(eye,hour,1.)
        records.append(struct.pack('<I4fI',w,*eye,hour,int.from_bytes(bytes([255,*rgb]),'big')))
    results=dict(capture=CAP.name,samples=len(records),overcast=1.0)
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        p=Path(tmp)
        src=p/'samples.bin'
        src.write_bytes(b''.join(records))
        results.update(sample_sha256=sha(src))
        for name,root,opts in [('before',checked_06c(),[]),('current',current,['-DCHECK_GRADIENT'])]:
            exe=p/(name+'.exe')
            dest=p/(name+'.bin')
            cmd=[TOOLS/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
                 '-DNOMINMAX','-DWIN32_LEAN_AND_MEAN',*opts,
                 '-I',root,'-I',XBOX/'input','-I',XBOX.parent/'include',
                 '-I',HERE,
                 HERE/'check_sky_gradient.cpp',root/'sky.cpp','-o',exe]
            subprocess.run(cmd,check=True,env=ENV,timeout=90)
            row=subprocess.run([exe,src,dest],cwd=MEDIA.parent,check=True,env=ENV,text=True,
                               stdout=subprocess.PIPE,timeout=90).stdout.strip().split()
            stats=dict(zip(['cases','matches','unmodified_tints','materials','gradient_vertices'],
                           map(int,row[:5]),strict=True))
            stats.update(max_level_error=float(row[5]),source=sha(root/'sky.cpp'),
                         bytes=dest.stat().st_size,sha256=sha(dest))
            print(name,stats,flush=True)
            results[name]=stats
        check((p/'before.bin').read_bytes()==(p/'current.bin').read_bytes(),
              'Unexpected change outside the sky tint')
    return results

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--src',type=Path,default=XBOX/'src')
    a.add_argument('--out',type=Path)
    args=a.parse_args()
    result=run(args.src.resolve())
    if args.out:
        with args.out.open('x') as f:json.dump(result,f,indent=2)
