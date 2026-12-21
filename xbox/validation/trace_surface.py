"""Trace a pixel in a recorded view back to the world geometry and its material layers.

Desktop read-only diagnostic. Actor and effect overlays are not evaluated.
Reports intersections in depth order before texture alpha or GPU raster tests.
"""
import argparse
from pathlib import Path
import json
import math
import mmap
import os
import struct
import subprocess
import tempfile
import numpy as np

from check_wrap import ROOT, BUILD05, require
from verify_release import digest
from check_lod import LAB
HERE = Path(__file__).resolve().parent
X = HERE.parent
MINGW = Path('C:/msys64/mingw64/bin')
PLACED = struct.Struct('<4Ii5f4B6f2I')


def snapshot(folder, src, data=BUILD05):
    env = dict(os.environ, PATH=str(MINGW)+';'+os.environ['PATH'])
    exe = folder / 'surfaces.exe'
    cmd = [MINGW/'g++.exe','-std=gnu++17','-O2','-fno-fast-math','-ffp-contract=off',
           '-DNOMINMAX','-DWIN32_LEAN_AND_MEAN','-DTEST_SURFACE_TRACE',
           '-I',HERE,'-I',X/'src','-I',X/'input','-I',ROOT/'reverse_engineering/native_prototype/zone_walk_link',
           '-I',ROOT/'include',HERE/'walk_test.cpp',X/'src/region.cpp',X/'src/media.cpp',
           X/'src/walk_bridge.cpp',X/'src/sky.cpp','-o',exe]
    subprocess.run(cmd,env=env,check=True,timeout=120)
    frames, result = folder / 'frames.bin', folder / 'draws.bin'
    with frames.open('xb') as f:
        for item in src:
            path = Path(item['file'])
            require(path.stat().st_size == 22808 and digest(path)==item['sha256'], 'Capture changed')
            f.write(path.read_bytes())
    subprocess.run([exe,'--surfaces',frames,result],cwd=data.parent,env=env,check=True,timeout=120)
    return result.read_bytes()


def scenes(meta, data=BUILD05):
    records = meta['samples']
    with tempfile.TemporaryDirectory(dir=LAB) as tmp:
        raw = snapshot(Path(tmp),records,data)
    pos = 0
    for item in records:
        src = Path(item['file']).read_bytes()
        w, tick = struct.unpack_from('<II',src,16)
        num, = struct.unpack_from('<I',raw,pos)
        mat = np.frombuffer(raw, '<f4', 16, pos+4).reshape(4,4).astype('f8')
        pos += 68
        placed = [PLACED.unpack_from(raw,pos+i*PLACED.size) for i in range(num)]
        pos += num*PLACED.size
        yield w, tick, mat, placed
    require(pos==len(raw),'Surface record size')


def transformed(a, place):
    at=place[0]
    n,ni,passes,skin = struct.unpack_from('<4I',a,at)
    require(n < 65536 and skin < 2 and ni < 1_000_000, 'Unexpected geometry')
    stride=36 if skin else 28
    vertices = np.ndarray((n,5),'<f4',a,offset=at+16,strides=(stride,4)).astype('f8')
    xyz=vertices[:,:3].copy()
    if place[-1]:
        x,y,z,yaw,scale=place[5:10]
        scale=scale if scale>0 else 1
        s,c=math.sin(yaw)*scale,math.cos(yaw)*scale
        xyz = xyz@np.array([[c,0,-s],[0,scale,0],[s,0,c]])+[x,y,z]
    material = at + 16 + stride*n
    indices = np.frombuffer(a,'<u2',ni,material+passes*72).copy()
    return xyz,vertices[:,3:5],material,passes,indices

def hit(a, place, m, xy):
    xyz,uv,p,passes,ix = transformed(a,place)
    # Homogeneous coordinates avoid losing triangles that cross the near plane.
    clip = xyz @ m[:3,:] + m[3,:]
    w = clip[:,3]
    if not len(ix) or max(w)<.1:
        return
    sx,sy = xy
    screen = np.column_stack((320*(w+clip[:,0]),240*w-224*clip[:,1],w))
    v = screen[:,:2] - np.outer(w,[sx,sy])
    for j in range(passes):
        layer = p + j*72
        first,count,tex,off,size,width,height=struct.unpack_from('<5I2H',a,layer)
        if not count or a[layer+29] not in (0,255):
            continue
        tri = ix[first:first+count].reshape(-1,3)
        t = v[tri]
        det = np.cross(t[:,:,0],t[:,:,1])
        den = det.sum(axis=1)
        for n in np.flatnonzero(((det.min(axis=1)>=-1e-9)|(det.max(axis=1)<=1e-9)) & (np.abs(den)>1e-9)):
            ids = tri[n]
            weights = det[n]/den[n]
            depth = w[ids]@weights
            if depth < .1:
                continue
            f = np.array(struct.unpack_from('<6f',a,layer+40)).reshape(3,2)
            mapped = uv[ids]@f[:2,:]+f[2,:]
            coord = weights@mapped
            # Quotient rule on u/w, v/w and 1/w at the pixel. This predicts
            # isotropic screen gradients, not a bit-accurate NV2A filter.
            slopes = np.linalg.solve(screen[ids], np.column_stack((mapped,np.ones(3))))
            grads = (slopes[:2,:2]-np.outer(slopes[:2,2],coord))*depth
            lam = math.log2(max(1e-12,np.linalg.norm(grads * [width,height],axis=1).max()))
            yield dict(mesh=place[0], model=f'{place[3]:08x}', kind=place[-1], pass_id=j,
                       position=layer, face=int(n), ids=ids.tolist(), tex=f'{tex:08x}',
                       tex_offset=off, size=size, dimensions=[width,height], mips=a[layer+24],
                       wrap=a[layer+25], blend=a[layer+26], alpha=a[layer+27],
                       layer=a[layer+28], material=a[layer+30], transform=f.ravel().tolist(),
                       rate=list(struct.unpack_from('<2f',a,layer+64)), area=float(den[n]),
                       depth=round(float(depth),4), xyz=(weights@xyz[ids]).round(4).tolist(),
                       uv=coord.round(5).tolist(), uv_at_corners=mapped.round(5).tolist(),
                       positions=xyz[ids].round(4).tolist(), predicted_mip=round(lam,4))


def trace(view, xy, directory=BUILD05):
    world,tick,m,draws=view
    with (directory/f'w{world}.geo').open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        hits=[v for d in draws for v in hit(data,d,m,xy)]
    hits.sort(key=lambda z:z['depth'])
    return dict(pixel=list(xy),world=world,tick=tick,draws=len(draws),hits=hits)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('samples',nargs='+',help='view,x,y in the original 640x480 capture')
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    meta=json.loads(args.manifest.read_text())
    requests = [tuple(map(int,s.split(','))) for s in args.samples]
    require(all(0<=i<len(meta['samples']) and 0<=x<640 and 0<=y<480 for i,x,y in requests),'Bad request')
    ids = sorted({i for i,x,y in requests})
    frames = dict(zip(ids,scenes(dict(samples=[meta['samples'][i] for i in ids])),strict=True))
    result=[]
    for i,x,y in requests:
        value=trace(frames[i],(x+.5,y+.5))
        value['view']=i
        result.append(value)
        print('view',i,x,y,'world',value['world'],value['draws'],'objects',len(value['hits']),'intersections')
        for row in value['hits'][:4]:
            print(*(row[k] for k in ('mesh','pass_id','face','tex','wrap','blend','depth','uv','predicted_mip')))
    if args.out:
        with args.out.open('x') as f:
            json.dump(result,f,indent=2)
            f.write('\n')


if __name__ == '__main__':
    main()
