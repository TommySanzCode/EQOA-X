"""Match complete 640 x 480 captures, then quantify the queue fix pixel by pixel."""
import argparse
from pathlib import Path
import json
from refresh_report import COLD,BLOCK,check,read,digest
from page_evidence import source,frames,compare,SHAPE
from turn_photos import load,difference

STEPS=(25,25,6,25,25,25,25,12,25,25,34,18,25,22)


def full_frames(old,new,receipt):
    record=read(receipt)
    plain,fixed,reference=record['captures']
    tags=[old,new,plain,fixed,reference]
    inputs=[source(t)[1] for t in tags]
    check([s['refresh'] for s in inputs[:2]]==['pages2bankphototurn','pages2guardphototurn'],'Wrong modes')
    check(all(s['samples']==inputs[0]['samples'] and s['media']['files']==inputs[0]['media']['files']
              for s in inputs),'Different inputs')
    trace={t:digest(COLD/t/'refresh.bin') for t in tags}
    check(all(trace[t]==sha for t,sha in record['captures'].items()),'Wrong earlier traces')
    a,b,c,d,r=[frames(t) for t in tags]
    # The old build referenced overwritten data. Record every difference
    # from the unguarded trace. Require the same calls, geometry and memory
    # reuse in both pairs, and exact RGB and variation in the repaired pair.
    drift=[dict(frame=i,old=x['rgb'],repeat=y['rgb'],protected=b[i]['preserved'])
           for i,(x,y) in enumerate(zip(c,a,strict=True)) if x['rgb']!=y['rgb']]
    for separate,measured in ((a,c),(b,d)):
        changes=compare(separate,measured,SHAPE+['banks','reused','stale'])
        check(not changes,('Different objects in the photo run',changes))
    check(not compare(b,d,['preserved','changed_ix','scenery_kib','rgb','variation']),'Different cache intervention')
    check(not compare(b,r,SHAPE+['rgb','variation']),'Different result from independent reference')
    captures=[]
    for cam,step in enumerate(STEPS):
        repaired=None
        for block in range(4):
            i=(4*cam+block)*BLOCK+step
            file=f'detail-{i:04d}.png'
            left,right=[COLD/t/file for t in (old,new)]
            x,y=load(left,a[i]),load(right,b[i])
            change=difference(x,y)
            check(not change['changed'] or b[i]['preserved'],'Unrelated pixel change')
            if repaired is not None:check(not difference(y,repaired)['changed'],'Inconsistent corrected frame')
            repaired=y
            captures.append(dict(camera=cam,step=step,frame=i,block=block,policy=b[i]['policy'],
                                 file=file,before=digest(left),after=digest(right),protected=b[i]['preserved'],
                                 **change))
    return dict(trace=trace,before=old,after=new,frames=len(captures),verified_pixels=640*480*len(captures),
                corrections=sum(bool(v['changed']) for v in captures),changed=sum(v['changed'] for v in captures),
                captures=captures,before_repeat_changes=drift,scope='Matched Xbox diagnostic turns in xemu. Images are the exact RGB before overlays. Selection uses one predetermined step per camera across all four sweeps.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old')
    p.add_argument('new')
    p.add_argument('receipt',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    r=full_frames(a.old,a.new,a.receipt)
    print(r['frames'],r['verified_pixels'],r['corrections'],r['changed'])
    for v in r['captures']:
        if v['changed']:print(v['file'],v['policy'],v['changed'],v['maximum'],v['bounds'])
    if a.out:
        if a.out.exists():check(read(a.out)==r,'Old results differ')
        else:
            with a.out.open('x') as f:json.dump(r,f,indent=2)
