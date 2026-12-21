"""Audit balanced cold scenery cache windows in the private Xbox test."""
from pathlib import Path
import argparse
import json
import statistics
from struct import unpack_from,iter_unpack
from report_graphics import LAB,COLD,digest,read,complete,check

ORDER=[0,1,3,2,1,2,0,3,2,3,1,0,3,0,2,1]
FIELDS='camera variant interval world reads bytes io errors triangles scenery batches vertices texture_loads'.split()
MEASURES=['world','reads','bytes','io']


def inspect(tag):
    root=COLD/tag
    meta=read(LAB/Path(read(root/'status.json')['disc']).stem/'build.json')
    check(meta.get('storage') and len(meta['samples'])==14,'Not a storage test')
    complete(root,meta['disc'])
    for sample in meta['samples']:
        check(digest(Path(sample['file']))==sample['sha256'],'Changed scene input')
    raw=(root/'storage.bin').read_bytes()
    check(unpack_from('<4I',raw)==(0x31545344,448,52,448) and len(raw)==16+52*448,'Partial rows')
    rows=[dict(zip(FIELDS,values)) for values in iter_unpack('<13I',raw[16:])]
    views=[]
    for i in range(14):
        group=rows[i*32:(i+1)*32]
        check([v['interval'] for v in group]==list(range(32)) and [v['variant'] for v in group]==2*ORDER and
              all(v['camera']==i and v['scenery'] and v['reads'] and not v['texture_loads'] and
                  not v['errors'] for v in group),'Different scene, texture loads or I/O error at camera '+str(i))
        evidence={}
        for name in ('vertices','batches','triangles','scenery'):
            check(len({v[name] for v in group})==1,'Changed '+name+' at '+str(i))
            evidence[name]=group[0][name]
        arms=[]
        for arm in range(4):
            samples=[r for r in group if r['variant']==arm]
            check(len(samples)==8,'Unbalanced')
            arms.append({k:statistics.mean(v[k] for v in samples) for k in MEASURES})
        for k in ('reads','bytes'):
            for t in (0,2):
                check(len({r[k] for r in group if r['variant']//2==t//2})==1,'Read count or size changed')
        check(arms[2]['reads']<=arms[0]['reads'] and arms[0]['bytes']<=arms[2]['bytes'] and
              3*arms[2]['bytes']<=4*arms[0]['bytes'],'Wrong read budget')
        views.append(dict(camera=i,counts=evidence,variants=arms))
    means=[{k:round(statistics.mean(v['variants'][j][k] for v in views),4) for k in MEASURES}
           for j in range(4)]
    effects={}
    for bit,label in ((1,'position'),(2,'larger')):
        changes=[]
        for v in views:
            times=v['variants']
            changes.append(sum(t['world']*(1 if j&bit else -1) for j,t in enumerate(times))/2)
        effects[label]=dict(mean=round(statistics.mean(changes),4),median=statistics.median(changes),
                            faster=sum(x<0 for x in changes),diff=changes)
    return dict(tag=tag,disc=meta['disc'],frames=len(rows),record_sha256=digest(root/'storage.bin'),
                scope='World geometry only. Forced Xbox client cache misses, warmed textures and file system.',
                methods=['06d','positioned','64 KiB','64 KiB positioned'],means=means,effects=effects,views=views)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag')
    p.add_argument('--save',action='store_true')
    args=p.parse_args()
    data=inspect(args.tag)
    print(args.tag,data['frames'],'frames')
    for k,r in zip(data['methods'],data['means']):print(k,r)
    for k,d in data['effects'].items():print(k,d['mean'],d['median'],d['faster'])
    if args.save:
        with (COLD/args.tag/'storage.json').open('x') as f:json.dump(data,f,indent=2)
