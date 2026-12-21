"""Check unmodified images of 06g against 06f from the same moving and fixed poses."""
import argparse
from pathlib import Path
import json
from evidence_06f import worlds
from report_graphics import LAB,COLD,check,digest,diff,read,replay
from fixture_layer import verify
HERE=Path(__file__).resolve().parent
REFERENCE={30:'boot-se0rzztj',28:'boot-_7c5asjm'}


def source(tag,base):
    info=read(COLD/tag/'status.json')
    name=Path(info['disc']).stem
    meta=read(LAB/name/'build.json')
    check(meta['profile'] and meta['deferred_readback'] and name in ('stable188','cameras190'),
          'Unexpected image mode')
    check(info['disc']==name+'.qcow2' and verify(name)['disc']==meta['disc'],'Wrong test image')
    path=LAB/name
    for item in ('Makefile','near_texture.h','near_texture_ids.h','media.cpp','mesh_stream.hpp','page_gap.h',
                 'region.cpp','scenery.inc','gpu_setup.inc','scenery_pages.h','scenery_groups.inc','field.vp'):
        check((path/item).read_text()==(base/item).read_text(),'Different replay source '+item)
    for item in ('actors.cpp','video.c'):
        expected='#define PROFILE_RENDER\n'+(base/item).read_text()
        if item=='video.c':expected+='\n'+(HERE/'inspection_frame.inc').read_text()
        check((path/item).read_text()==expected,'Unexpected instrumentation in '+item)
    return meta


def compare(tag,count,base):
    previous=REFERENCE[count]
    old,new=replay(previous,count),replay(tag,count)
    check(old['samples']==new['samples'],'Different poses')
    meta=source(tag,base)
    check(meta['media']['files']==read(LAB/old['name']/'build.json')['media']['files'],'Changed assets')
    views=[]
    for i,(a,b,w) in enumerate(zip(old['views'],new['views'],worlds(meta),strict=True)):
        before,after=COLD/previous/a['image'],COLD/tag/b['image']
        delta=diff(before,after)
        keys='triangles vertices scenery_drawn actors_drawn'.split()
        check(all(a['median'][k]==b['median'][k] for k in keys),'Geometry difference at '+str(i))
        views.append(dict(index=i,world=w,pose=old['samples'][i]['sha256'],old=digest(before),
            new=digest(after),delta=delta,draw={k:b['median'][k] for k in keys+['batches']},
            old_batches=a['median']['batches']))
    changed=[v['index'] for v in views if v['delta']['count'] or v['delta']['maximum']]
    return dict(before=previous,after=tag,views=views,changed=changed,
                regrouped=sum(v['draw']['batches']!=v['old_batches'] for v in views))


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('tag')
    a.add_argument('count',type=int,choices=sorted(REFERENCE))
    a.add_argument('--out',type=Path)
    args=a.parse_args()
    r=compare(args.tag,args.count,HERE.parent/'src')
    print(len(r['views']),'views. Changed pixels at',r['changed'],'regrouped',r['regrouped'])
    if args.out:
        if args.out.exists():check(read(args.out)==r,'Earlier record differs')
        else:
            with args.out.open('x') as f:json.dump(r,f,indent=2)
    if r['changed']:raise SystemExit(1)
