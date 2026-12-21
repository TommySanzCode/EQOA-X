"""Match the exact input frames of the guarded renderer to the earlier capture."""
import argparse
from collections import Counter
from pathlib import Path
import json
from refresh_report import COLD,BLOCK,decode,check,read,digest
from page_evidence import source,frames,compare,SHAPE
from page_report import analyze


def pair(old,fixed,reference=None):
    runs=[old,fixed]+([reference] if reference else [])
    check(len(runs)==len(set(runs)),'Repeated capture')
    src=[source(t)[1] for t in runs]
    check(all(s['samples']==src[0]['samples'] and s['media']['files']==src[0]['media']['files']
              for s in src),'Different scenes')
    check(src[0]['refresh']=='pages2bankturn' and src[1]['refresh']=='pages2guardturn',
          'Expected the same bank mode with the index guard added')
    meta=[analyze([t]) for t in runs]
    a,b=[frames(t) for t in runs[:2]]
    change=compare(a,b,SHAPE+['reused','banks'])
    check(not change,('Unmatched camera layout',change))
    if reference:
        other=frames(reference)
        check(not compare(a,other,SHAPE),'Reference has different objects')
    rescued=[]
    unrelated=[]
    cameras=Counter()
    totals=Counter()
    totals.update(events=0,protected_frames=0,corrected=0,protected_same=0,other_changes=0)
    for i,(prev,now) in enumerate(zip(a,b,strict=True)):
        check(not now['changed_ix'],'Corrupt submitted indices')
        changed=prev['rgb']!=now['rgb']
        reason=now['preserved']
        data=dict(camera=now['camera'],frame=now['frame'],policy=now['policy'],guard=reason,
                  before=prev['rgb'],after=now['rgb'],variation=now['variation']-prev['variation'])
        if reference:
            data['reference']=other[i]['rgb']
            totals['before_reference_diffs']+=int(prev['rgb']!=other[i]['rgb'])
            totals['after_reference_diffs']+=int(now['rgb']!=other[i]['rgb'])
        if reason:
            cameras[str(now['camera'])]+=1
            totals['events']+=reason
            totals['protected_frames']+=1
            totals['corrected' if changed else 'protected_same']+=1
            rescued.append(data)
        elif changed:
            unrelated.append(data)
            totals['other_changes']+=1
    return dict(captures={t:digest(COLD/t/'refresh.bin') for t in runs},frames=len(a),
                across_sweeps=[m['rgb_steps'] for m in meta],steps=meta[0]['steps'],counts=dict(totals),
                cache_kib=sorted(set(r['scenery_kib'] for r in b)),protected_by_camera=dict(cameras),
                protected=rescued,other=unrelated,
                scope='First and second runs have identical per-frame geometry, bank and reuse counts. Corrected means a changed RGB hash on a protected frame. Optional reference uses a different bank layout. No physical console or PS2 comparison.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old')
    p.add_argument('fixed')
    p.add_argument('--reference')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    r=pair(a.old,a.fixed,a.reference)
    print(r['counts'],r['across_sweeps'],r['cache_kib'],r['protected_by_camera'])
    if a.out:
        if a.out.exists():check(read(a.out)==r,'Saved comparison differs')
        else:
            with a.out.open('x') as f:json.dump(r,f,indent=2)
