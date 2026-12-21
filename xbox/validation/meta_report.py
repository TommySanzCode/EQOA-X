"""Verify cold actor reloads, bytes, geometry and optional exact image pairs."""
import argparse
import json
from pathlib import Path
from statistics import mean,median
from struct import iter_unpack,unpack_from
from report_graphics import LAB,COLD,digest,read,complete,replay,check,diff

ORDER=[0,1,1,0,1,0,0,1]*4
FIELDS='camera variant interval actors_ms reads bytes io errors triangles scenery batches vertices texture_loads'.split()
METRICS=['actors_ms','reads','bytes','io']


def actors(meta):
    path=Path(meta['media']['source'])/'actors.idx'
    check(digest(path)==meta['media']['files']['actors.idx'],'Different actor index')
    data=path.read_bytes()
    count=unpack_from('<I',data,4)[0]
    check(len(data)==16+200*count,'Bad index size')
    records=[unpack_from('<6I',data,16+200*i) for i in range(count)]
    return {r[0]:r[5] for r in records if r[5]}


def expected(sample,table):
    p=Path(sample['file'])
    check(digest(p)==sample['sha256'],'Changed input')
    data=p.read_bytes()
    magic,size,_,count=unpack_from('<4I',data)
    check(magic==826688344 and len(data)==size==22808 and count<=48,'Unexpected scene')
    ids=[unpack_from('<II',data,788+344*i) for i in range(count)]
    names=[model for _,model in dict.fromkeys(ids) if model in table]
    return [(len(items),sum(table[x] for x in items)) for items in (names,set(names))]


def inspect(tag):
    root=COLD/tag
    meta=read(LAB/Path(read(root/'status.json')['disc']).stem/'build.json')
    check(meta.get('restart')=='cost' and meta['profile'] and len(meta['samples'])==14,'Not an actor trial')
    complete(root,meta['disc'])
    table=actors(meta)
    raw=(root/'metacost.bin').read_bytes()
    check(unpack_from('<4I',raw)==(0x31414D58,448,52,448) and len(raw)==16+52*448,'Partial rows')
    rows=[dict(zip(FIELDS,v,strict=True)) for v in iter_unpack('<13I',raw[16:])]
    views=[]
    for i,sample in enumerate(meta['samples']):
        group=rows[i*32:(i+1)*32]
        check([r['interval'] for r in group]==list(range(32)) and [r['variant'] for r in group]==ORDER and
              all(r['camera']==i and not r['errors'] and not r['texture_loads'] for r in group),
              'Sequence, read or texture change at '+str(i))
        draw={}
        for k in ('vertices','triangles','batches','scenery'):
            check(len({r[k] for r in group})==1,'Draw changed at '+str(i))
            draw[k]=group[0][k]
        targets=expected(sample,table)
        arms=[]
        for arm in range(2):
            data=[r for r in group if r['variant']==arm]
            found={(r['reads'],r['bytes']) for r in data}
            check(len(data)==16 and found=={targets[arm]},('Unexpected reads',i,arm,found,targets[arm]))
            arms.append({k:mean(r[k] for r in data) for k in METRICS})
        views.append(dict(camera=i,draw=draw,variants=arms))
    per_pass=[{k:sum(v['variants'][j][k] for v in views) for k in METRICS} for j in range(2)]
    change=[v['variants'][0]['actors_ms']-v['variants'][1]['actors_ms'] for v in views]
    effects=dict(mean_saved_ms=round(mean(change),3),median_saved_ms=median(change),
                 faster=sum(t>0 for t in change),differences=change)
    return dict(tag=tag,disc=meta['disc'],frames=len(rows),record_sha256=digest(root/'metacost.bin'),
                scope='Actor table cleared before every frame, warmed textures and geometry. Totals for one pass of all cameras.',
                methods=['06e','copy from a parsed instance'],per_pass=per_pass,impact=effects,views=views)


def images(tag):
    results=replay(tag)
    meta=read(LAB/results['name']/'build.json')
    check(meta.get('restart')=='pictures' and meta['deferred_readback'],'Wrong image fixture')
    hashes=[]
    for i in range(0,14,2):
        a,b=results['samples'][i:i+2]
        check(a==b and digest(Path(a['file']))==a['sha256'],'Different pose')
        before,after=[COLD/tag/results['views'][j]['image'] for j in (i,i+1)]
        check(diff(before,after)['count']==0,'Pixels changed in pair '+str(i//2))
        hashes.append(dict(scene=a['sha256'],before=digest(before),after=digest(after)))
    return dict(tag=tag,disc=meta['disc'],pairs=hashes)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag')
    p.add_argument('--images',action='store_true')
    p.add_argument('--save',action='store_true')
    a=p.parse_args()
    result=images(a.tag) if a.images else inspect(a.tag)
    if a.save:
        with (COLD/a.tag/'actor-restart.json').open('x') as f:json.dump(result,f,indent=2)
    if a.images:print(len(result['pairs']),'identical pose pairs')
    else:print(result['per_pass'],result['impact'])
