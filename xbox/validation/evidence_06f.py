"""Recheck raw display histories, actor reloads and 06e/06f scene images."""
from pathlib import Path
from struct import unpack_from
import json

import display_compare
import flip_report
import meta_report
import refresh_report
from evidence_06e import GENERAL,checked_replay
from report_graphics import LAB,COLD,check,digest,diff,read,replay
from reviewed import checked_06f

HERE=Path(__file__).resolve().parent
REFRESH={143:['boot-n8zhsrkp','boot-yn_tqmvs'],147:['boot-2eh3s8_b','boot-lrtqthpx'],
         150:['boot-qg2d58al','boot-tekacomp'],151:['boot-pc9051mg','boot-evmzkgfe'],
         153:['boot-_boh_0ea','boot-e_20rb22'],154:['boot-xq12ivtz','boot-0gulkjk6'],
         155:['boot-cnq_o619','boot-8mpo26vh']}
METADATA=['boot-dqhn5jtk','boot-kwzs0cpl']
POSES='boot-7zebbvz2'
FINAL=[154,155]


def worlds(r):
    original=[]
    for sample in r['samples']:
        p=Path(sample['file'])
        check(digest(p)==sample['sha256'],'Input pose changed')
        data=p.read_bytes()
        magic,size,_,_,world=unpack_from('<5I',data)
        check(magic==0x31464358 and size==len(data) and world in range(6),'Unexpected pose')
        original.append(world)
    return original


def display(trial):
    tags=REFRESH[trial]
    d=display_compare.report(tags)
    check(read(LAB/f'display{trial}.json')==d,'Changed blank counts')
    if trial>=150:
        flips=flip_report.inspect(tags)
        check(read(LAB/f'flip{trial}.json')==flips and flips['measurements']==d,'Changed late frames')
        d['recovery']=flips['counters']
    for tag in tags:
        name=Path(read(COLD/tag/'status.json')['disc']).stem
        meta=checked_replay(tag,name)
        check(not meta['deferred_readback'] and meta['profile'],'Invalid timing fixture')
        check(len(meta['samples'])==14 and all(s['sha256']==v['pose'] for s,v in
              zip(meta['samples'],d['cameras'],strict=True)),'Mismatch between runs')
        for item,w in zip(d['cameras'],worlds(meta),strict=True):
            check(item.setdefault('world',w)==w,'World changed')
    if trial in FINAL:
        check(d['method']=='acquired' and all(t['frames']==1792 for t in d['totals']),
              'Incomplete final display trial')
        verified=d['recovery'][1]
        check(verified['missed']==verified['recovered'] and not d['totals'][1]['extra'],
              'Expected one-blank recoveries')
    return d


def strip(tag,cam,arm):
    # A continuous window from the first eligible block, separate from
    # the two-run totals. Keep the age at the left edge of the window.
    block=refresh_report.BLOCK
    rows,events=refresh_report.decode(COLD/tag/'refresh.bin')
    start=next(i for i,v in enumerate(rows) if v['camera']==cam and v['policy']==arm)
    lo,hi=rows[start+6]['acquired'],rows[start+block-2]['acquired']
    front=None
    age=0
    result=[]
    for number,selected,expected,_ in events:
        if number>hi:break
        age=age+1 if front==selected else 1
        front=selected
        if number>lo:result.append([age,int(bool(expected and selected!=expected))])
    check(len(result)==hi-lo and result,'Short display window')
    return result


def actors():
    tests=[]
    for tag in METADATA:
        r=meta_report.inspect(tag)
        check(r==read(COLD/tag/'actor-restart.json') and r['frames']==448,'Changed actor trial')
        tests.append(r)
    shots=meta_report.images(POSES)
    check(shots==read(COLD/POSES/'actor-restart.json'),'Changed actor images')
    return dict(tests=tests,images=shots)


def images(tag):
    base=checked_06f()
    old,new=replay(GENERAL,30),replay(tag,30)
    check(old['samples']==new['samples'],'Not the same 30 poses')
    source=LAB/new['name']
    meta=checked_replay(tag,new['name'])
    check(meta['profile'] and meta['deferred_readback'] and new['name']=='stable160',
          'Wrong capture mode')
    for name in ('Makefile','near_texture.h','near_texture_ids.h','media.cpp','mesh_stream.hpp',
                 'region.cpp','scenery.inc','gpu_setup.inc'):
        check((source/name).read_text()==(base/name).read_text(),'Different replay source '+name)
    for name in ('actors.cpp','video.c'):
        expected='#define PROFILE_RENDER\n'+(base/name).read_text()
        if name=='video.c':expected+='\n'+(HERE/'inspection_frame.inc').read_text()
        check((source/name).read_text()==expected,'Unexpected instrumentation in '+name)
    proof=read(COLD/GENERAL/'actor-check.json')
    views=[]
    for i,(a,b,w) in enumerate(zip(old['views'],new['views'],worlds(meta),strict=True)):
        before,after=COLD/GENERAL/a['image'],COLD/tag/b['image']
        check(digest(before)==proof['images'][i]['sha256'],'Original comparison changed')
        delta=diff(before,after)
        check(not delta['count'] and not delta['maximum'],'Different image at '+str(i))
        keys='triangles batches vertices scenery_drawn actors_drawn'.split()
        check(all(a['median'][k]==b['median'][k] for k in keys),'Changed draw counts')
        views.append(dict(index=i,world=w,pose=old['samples'][i]['sha256'],old=digest(before),
                          new=digest(after),delta=delta,draw={k:b['median'][k] for k in keys}))
    return dict(before=GENERAL,after=tag,views=views)
