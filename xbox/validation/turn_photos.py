"""Locate moving-image differences and verify that captured pixels match the guest."""
from pathlib import Path
import argparse
import json
import struct
from PIL import Image
import numpy as np
from refresh_report import COLD,check,decode,read
from report_graphics import digest


def fingerprint(array):
    h=2166136261
    for (v,) in struct.iter_unpack('<I',array.tobytes()):h=((h^v)*16777619)&0xffffffff
    return h


def load(path,row=None):
    with Image.open(path) as photo:
        check(photo.mode=='RGB' and photo.size==(640,480) and photo.format=='PNG','Unexpected turn file')
        color=np.array(photo,dtype=np.int16)
    if row is not None:
        bits=color.astype('<u4')
        packed=(bits[:,:,0]<<16)|(bits[:,:,1]<<8)|bits[:,:,2]
        check(row['rgb']==fingerprint(packed) and row['variation']==int(np.count_nonzero(packed!=packed[0,0])),
              'Image differs from checksum '+path.name)
    return color


def difference(x,y):
    diff=np.max(np.abs(x-y),axis=2)
    row,column=np.nonzero(diff)
    return dict(changed=int(row.size),maximum=int(diff.max()),at_least_three=int(np.count_nonzero(diff>=3)),
        bounds=[int(column.min()),int(row.min()),int(column.max()),int(row.max())] if row.size else None,
        per_band=[int(np.count_nonzero(d)) for d in np.split(diff,6)])


def batch(folder,cam,rows=None):
    photos=[]
    hashes=[]
    for j in range(4):
        i=cam*4+j
        path=folder/f'step-{i:02d}.png'
        photos.append(load(path,rows[i*40+25] if rows else None))
        hashes.append(digest(path))
    # ABBA on even cameras, BAAB on odd cameras.
    if cam%2:photos=[photos[i] for i in [1,0,3,2]]
    return dict(camera=cam,files=hashes,control=difference(photos[0],photos[3]),
                candidate=difference(photos[1],photos[2]),between=difference(photos[0],photos[1]))


def measure(tag):
    folder=COLD/tag
    rows,_=decode(folder/'refresh.bin')
    summary=read(folder/'refresh.json')
    check(all(r.get('record_version')==2 for r in rows) and summary['trace']==digest(folder/'refresh.bin'),
          'Not an audited replay')
    views=[batch(folder,cam,rows) for cam in range(14)]
    return dict(capture=tag,step=25,trace=summary['trace'],views=views)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    r=measure(a.tag)
    for view in r['views']:
        print(view['camera'],[(view[k]['changed'],view[k]['maximum']) for k in ('control','candidate','between')],
              view['between']['per_band'])
    if a.out:
        if a.out.exists():check(read(a.out)==r,'Existing measurements differ')
        else:
            with a.out.open('x') as f:json.dump(r,f,indent=2)
