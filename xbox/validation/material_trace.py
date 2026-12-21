"""Locate the first changed GPU material field at a repeated camera."""
import argparse
from collections import Counter
import json
from pathlib import Path
from struct import iter_unpack,unpack_from
from page_evidence import source,frames
from refresh_report import COLD,read,digest,check,BLOCK
from display_compare import report

KEYS='hash kind offset tests tint format wrap filter'.split()+['rgba'+str(n) for n in range(16)]


def inspect(tag):
    spec=source(tag)[1]
    check(spec['refresh'] in ('pages2guarddetailsturn','pages2colordetailsturn') and len(set(v['sha256'] for v in spec['samples']))==1,
          'Expected a single repeated view')
    report([tag])
    rows=frames(tag)
    path=COLD/tag/'material-trace.bin'
    data=path.read_bytes()
    version,count,events,errors=unpack_from('<4I',data)
    check(version==1 and not errors and len(data)==16+52*4*192,'Incomplete material trace')
    check(sum(v['materials'] for v in rows)==count and
          all(not v['stale'] and not v['changed_ix'] for v in rows),'Unmatched material count or altered mesh')
    differences=[]
    step=[]
    for i,v in enumerate(rows):
        ref=rows[i%BLOCK]
        changed=[k for k in ['triangles','vertices','actors','models','materials','constants','material_sum',
                             'material_order','batches','rgb','variation'] if v[k]!=ref[k]]
        if changed:step.append(dict(frame=i,changed=changed))
    for j,x in enumerate(iter_unpack('<52I',data[16:])):
        if j>=events:break
        camera,frame,index,policy=x[:4]
        current=camera*4*BLOCK+frame
        a,b=rows[frame%BLOCK],rows[current]
        check(b['camera']==camera and b['frame']==frame and b['policy']==policy and b['materials']>index,
              'Changed call coordinates')
        before=x[4:28]
        after=x[28:]
        changes={key:[v,w] for key,v,w in zip(KEYS,before,after,strict=True) if v!=w}
        check(bool(changes),'Identical material logged')
        differences.append(dict(camera=camera,frame=frame,step=frame%BLOCK,policy=policy,call=index,
                                rgb_changed=a['rgb']!=b['rgb'],fields=changes,
                                original=dict(zip(KEYS,before,strict=True))))
    return dict(capture=tag,trace=digest(path),refresh=digest(COLD/tag/'refresh.bin'),
                inputs=count,differences=events,truncated=max(0,events-192),
                step_differences=dict(Counter(k for v in step for k in v['changed'])),
                fields=dict(Counter(k for e in differences for k in e['fields'])),
                events=differences,steps=step)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    r=inspect(a.tag)
    print(r['inputs'],r['differences'],r['truncated'],r['step_differences'],r['fields'])
    for e in r['events'][:4]:print(e['camera'],e['frame'],e['call'],e['original']['kind'],e['fields'])
    if a.out:
        if a.out.exists():check(read(a.out)==r,'Previous trace changed')
        else:
            with a.out.open('x') as f:json.dump(r,f,indent=2)
