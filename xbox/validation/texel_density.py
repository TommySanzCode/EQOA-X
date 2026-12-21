"""Inventory world texture densities using the verified mesh and original material inputs."""
import argparse
import json
import os
import subprocess
import tempfile
import numpy as np
from pathlib import Path
from trace_surface import HERE, LAB, MINGW, X, BUILD05, digest, require
from lod_metrics import components, classify

DENSITY=np.dtype([(k,'<u4') for k in 'world mesh layer texture mode'.split()] +
                 [(k,'<f4') for k in 'rms average low high geometric tilt'.split()])

def scan():
    root=LAB/'lod107'
    receipt=json.loads((root/'receipt.json').read_text())
    for w in range(7):
        name=f'w{w}.geo'
        require(receipt['checked'][name]==digest(BUILD05/name),'Unexpected geometry')
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        d=Path(tmp)
        env=dict(os.environ,PATH=str(MINGW)+';'+os.environ['PATH'])
        exe=d/'density.exe'
        cmd=[MINGW/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
             '-I',X/'src','-I',root,HERE/'texel_density.cpp','-o',exe]
        subprocess.run(cmd,env=env,check=True,timeout=120)
        subprocess.run([exe,BUILD05,d/'table.bin'],env=env,check=True,timeout=240)
        a=np.fromfile(d/'table.bin',DENSITY).view(np.recarray)
        require(len(a)==453245 and (np.diff(keys(a).astype('i8'))>0).all(),'Wrong layer count or directory')
        return a

def keys(a):
    return (a.world.astype('u8')<<32) | a.layer

def lookup(a,world,density):
    x=(world.astype('u8')<<32)|a.layer
    pos=np.searchsorted(keys(density),x)
    d=density[pos].view(np.recarray)
    require((keys(d)==x).all() and (a.texture==d.texture).all() and (a.mesh==d.mesh).all() and
            ((a.mode&0x1ffff)==(d.mode&0x1ffff)).all(),'Wrong layer')
    return d

def inputs(path,bank):
    import struct
    dat=path.with_suffix('.npy')
    info=json.loads(path.read_text())
    require(info['sha256']==digest(dat),'Altered sample file')
    a=np.load(dat,allow_pickle=False).view(np.recarray)
    world=np.array([struct.unpack_from('<I',Path(q['file']).read_bytes(),16)[0] for q in info['samples']])
    return a,lookup(a,world[a['view']],bank)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    if a.out.exists():raise FileExistsError(a.out)
    bank=scan()
    with a.out.open('xb') as f:np.save(f,bank,allow_pickle=False)
    print(len(bank),'layers',len(np.unique(bank.texture)),'textures',digest(a.out))
