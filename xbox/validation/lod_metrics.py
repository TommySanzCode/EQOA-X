"""Compare estimated Xbox texture footprints with original PS2 distance commands.

Only submitted world objects are evaluated. Characters, UI, sky, point effects
and a bit-accurate rasterizer are outside this estimate. All comparisons use
the same baseline sample grid and estimate which base layers pass alpha.
"""
import argparse
from pathlib import Path
import json
import mmap
import os
import subprocess
import tempfile
import struct
import numpy as np
from check_wrap import BUILD05, require
from trace_surface import LAB, HERE, X, MINGW, digest, snapshot

DT=np.dtype([(k,'<u4') for k in 'view pixel mesh layer texture mode'.split()] +
            [(k,'<f4') for k in 'depth estimated desired normal_y density area box scale u v'.split()])

def record(paths,step):
    samples=[v for path in paths for v in json.loads(path.read_text())['samples']]
    receipt=json.loads((LAB/'lod107/receipt.json').read_text())
    worlds=[]
    for f in samples:
        w=struct.unpack_from('<I',Path(f['file']).read_bytes(),16)[0]
        if w in worlds:continue
        worlds.append(w)
        for ext in ('geo','tex'):
            name=f'w{w}.'+ext
            require(receipt['checked'][name]==digest(BUILD05/name),'Changed media')
    with tempfile.TemporaryDirectory(dir=LAB) as d:
        folder=Path(d)
        snapshot(folder,samples)
        env=dict(os.environ,PATH=str(MINGW)+';'+os.environ['PATH'])
        exe=folder/'levels.exe'
        cmd=[MINGW/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
             '-I',X/'src','-I',LAB/'lod107',HERE/'lod_metrics.cpp','-o',exe]
        subprocess.run(cmd,env=env,check=True,timeout=120)
        rows=folder/'projections.bin'
        subprocess.run([exe,folder/'draws.bin',folder/'frames.bin',rows,BUILD05,str(step)],
                       env=env,check=True,timeout=240)
        a=np.fromfile(rows,DT).view(np.recarray)
        require(len(a)>0 and all(np.isfinite(a[s]).all() for s in DT.names[6:]),'Non-finite row')
        return a,samples

def components(a):
    k=a.mode&127
    high=((a.mode>>8)&15).astype('f8')-1
    target=np.clip(a.desired,0,high)
    native=np.clip(a.estimated,0,high)
    require(np.max(np.abs(a.desired-(np.log2(a.depth)-k/16)))<2e-5,'Wrong distance rule')
    require((k>0).all() and (high>=1).all(),'Missing layer or no chain')
    return k,high,target,native

def classify(a):
    return (((a.mode>>17)&1)*2+((a.mode>>12)&15==4)).astype(int)

def score(a):
    k,high,target,native=components(a)
    base=np.where(a.box+.025<2**(k/16),0,native)
    return dict(samples=len(a),textures=len(np.unique(a.texture)),
                area=len(np.unique(a.layer)),ps2_base=int((target==0).sum()),
                native_base=int((native==0).sum()),too_fine=int((native<target-.5).sum()),
                too_coarse=int((native>target+.5).sum()),mean_error=float(np.mean(abs(native-target))),
                box_error=float(np.mean(abs(base-target))),
                slope=np.quantile(a.estimated-a.desired,[.1,.5,.9]).round(3).tolist())

def audit(a):
    kind=classify(a)
    result={'all':score(a)}
    for i,name in enumerate(['terrain','terrain_detail','scenery','scenery_detail']):
        if (kind==i).any():result[name]=score(a[kind==i])
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path,nargs='+')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--step',type=int,choices=range(1,17),default=4)
    args=p.parse_args()
    out=args.out
    raw=out.with_suffix('.npy')
    if out.exists() or raw.exists():raise FileExistsError(out)
    rows,samples=record(args.manifest,args.step)
    values=audit(rows)
    print(json.dumps(values))
    with raw.open('xb') as f:np.save(f,rows,allow_pickle=False)
    with out.open('x') as f:json.dump(dict(samples=samples,step=args.step,sha256=digest(raw),
                                           summary=values),f,indent=2)
