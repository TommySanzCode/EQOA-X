"""Verify stable particle batches, header lookup counts and unchanged display pixels."""
import argparse
import json
from pathlib import Path
from report_graphics import COLD, LAB, digest, read, replay, diff, check


def inspect(tag):
    cap=COLD/tag
    runs=replay(tag)
    meta=read(LAB/runs['name']/'build.json')
    check(meta.get('swarm_probe') and len({v['file'] for v in runs['samples']})==1,'Expected one repeated swarm pose')
    sample=runs['samples'][0]
    check(digest(Path(sample['file']))==sample['sha256'],'Wrong recording')
    raw=[json.loads(l) for l in (cap/'startup.jsonl').read_text().splitlines()]
    rows=[]
    for i,shot in enumerate(runs['views']):
        probes=[s['swarm'] for s in raw if s.get('scene')==20+i and s.get('swarm',{}).get('camera')==i]
        check(len(probes)>=5 and all(x==probes[0] for x in probes),'Inconsistent emitter state')
        r=probes[0]
        check(r['model']==0x3670482d and r['steps']==(45 if i>=12 else 16)
              and r['mode']==(i-11 if i>=12 else i%3) and r['overflow']==0 and
              r['reads']==(0 if r['mode']==2 else r['requested']) and r['quads']>0,
              'Unexpected swarm delivery')
        rows.append(dict(**r,file=shot['image'],sha256=digest(cap/shot['image'])))
    pairs=[]
    for name,i in zip(('6','18','42','recorded','6 late'),(1,4,7,10,12)):
        a,b=rows[i:i+2]
        check(all(a[k]==b[k] for k in ('steps','requested','batches','quads')),'Changed particles')
        delta=diff(cap/a['file'],cap/b['file'])
        check(delta['count']==0,'Swarm image drift')
        affected=None
        if i<12:affected=diff(cap/rows[i-1]['file'],cap/a['file'])['count']
        pairs.append(dict(distance=name,quads=a['quads'],batches=a['batches'],before=a['reads'],
                          revised=b['reads'],changed=delta['count'],visible_pixels=affected))
    check(pairs[0]['visible_pixels'] and pairs[0]['before']==16,'No close swarm control')
    return dict(tag=tag,views=rows,pairs=pairs)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    data=inspect(a.tag)
    for row in data['pairs']:print(row)
    if a.out:
        with a.out.open('x') as f:json.dump(data,f,indent=2)
